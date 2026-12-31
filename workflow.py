import hashlib, math, re, json
from local_ai import generate
import knowledge
import time, os, logging, local_ai, functools
from observability import span
from typing import TypedDict
from sqlalchemy import func, select
from langgraph.graph import StateGraph, START, END
from storage import docs, db, pg, sqlite_vec
from engine import BANK, review, plan

def embed(text):
    v=[0.0]*256
    for term in re.findall('[a-z0-9]{3,}',text.lower()):
        v[hashlib.sha256(term.encode()).digest()[0]]+=1
    scale=math.sqrt(sum(x*x for x in v)) or 1
    v=[x/scale for x in v]
    return v if pg else sqlite_vec.serialize_float32(v)

def seed():
    with db.begin() as c:
        for track,rows in BANK.items():
            for i,(q,(_,note)) in enumerate(rows):
                key=f'{track} / {i+1}'
                if not c.scalar(select(docs.c.id).where(docs.c.id==key)):
                    c.execute(docs.insert().values(id=key,track=track,body=note,embedding=embed(q+' '+note)))

def lexical_db_search(track,text):
    v=embed(text)
    distance=docs.c.embedding.cosine_distance(v) if pg else func.vec_distance_cosine(docs.c.embedding,v)
    with db.connect() as c:
        return [dict(r) for r in c.execute(select(docs.c.id,docs.c.body).where(
            docs.c.track==track).order_by(distance).limit(2)).mappings()]

def retrieve(track,text):
    hits=knowledge.search(track,text)
    if hits and hits[0]['method']=='lexical':
        # Include a vector-database candidate when local model files are absent.
        for r in lexical_db_search(track,text):
            if not any(x['id']==r['id'] for x in hits):
                hits.append(dict(**r,method='hashed vector',chunk=1))
                break
    return hits

def prepare(p,memory=None):
    items=plan(p.track,p.resume,p.job)
    if memory and not p.track.endswith(' Lab'):
        # Revisit two weak topics and introduce unseen questions.
        indices=[int(k) for k,v in sorted(memory.items(),key=lambda pair:pair[1]) if v<65][:2]
        indices.extend(x['index'] for x in items if x['index'] not in indices and (p.resume or p.job))
        indices.extend(i for i in range(len(BANK[p.track])) if str(i) not in memory and i not in indices)
        indices.extend(i for i in range(len(BANK[p.track])) if i not in indices)
        items=[dict(index=i,q=BANK[p.track][i][0]) for i in indices[:5]]
    if p.ai and (p.resume.strip() or p.job.strip()) and not p.track.endswith(' Lab'):
        original=[x['q'] for x in items]
        references=retrieve(p.track,p.job+' '+p.resume+' '+original[0])
        raw=generate('Rewrite all five questions as concrete scenarios about the project in the resume. Refer to the specific project or job requirements in each question. Keep the same topics in the same order. Return JSON with questions, an array of five short strings. No answers or personal identifiers.',
            dict(questions=original,notes=references,resume=p.resume[:1100],role=p.job[:900]))
        qs=json.loads(raw)['questions']
        if len(qs)!=5 or not all(isinstance(q,str) and 5<len(q)<700 for q in qs): raise ValueError
        for item,q in zip(items,qs):
            item['q']=q
        # Small models sometimes repeat the entire bank. Ground one prompt
        # in a short project excerpt without copying contact fields.
        lines=re.split(r'[\n.!?]+',p.resume+'\n'+p.job)
        projects=[x.strip() for x in lines if 12<len(x.strip())<180 and
                  not re.search(r'@|https?:|\d{5}',x) and
                  re.search(r'\b(built|created|developed|designed|implemented|managed|deployed|build|design|develop)\b',x,re.I)]
        if projects:
            excerpt=projects[0]
            terms=set(re.findall('[a-z]{4,}',excerpt.lower()))
            match=max(items,key=lambda x:len(terms & set(re.findall('[a-z]{4,}',x['q'].lower()))))
            match['q']=f'Consider this project: “{excerpt}”. {match["q"]} Use the project as your example.'
    return items

class Turn(TypedDict,total=False):
    session:dict
    answer:str
    result:tuple
    sources:list
    evidence:str
    events:list
    retry:int
    decision:str
    semantic_match:float

def current(t):
    s=t['session']
    item=s['items'][s['step']]
    return s,item,BANK[s['track']][item['index']]

def librarian(t):
    s,item,(q,(_,hint))=current(t)
    query=q+' '+item['q'][:180]+' '+t['answer'][:160]
    hits=retrieve(s['track'],query)
    similarity=0.
    if knowledge.available() and t['answer'] and s['ai']:
        try:
            a,b=knowledge.encode([hint,t['answer'][:800]])
            similarity=float(a@b)
        except Exception: pass
    return dict(sources=hits,semantic_match=similarity)

def researcher(t):
    s,item,(q,(_,hint))=current(t)
    tools={'lookup':'Search the study library for a concept','prior':'Read the previous score for this topic','rubric':'Read the grading reference'}
    call={'tool':'rubric','query':q}
    try:
        request=json.loads(local_ai.generate('Select one listed tool for the evaluator. Return tool and a short search query as JSON.',
            dict(tools=tools,topic=q,answer=t['answer'][:500],has_prior=str(item['index']) in s.get('memory',{}))))
        if request.get('tool') in tools and isinstance(request.get('query'),str): call=request
    except Exception:
        logging.warning('Tool selection failed. Using the rubric.')
    name=call['tool']
    if name=='lookup':
        extra=knowledge.search(s['track'],call['query'][:150] or q,1)[0]
        evidence=extra['body']
    elif name=='prior':
        evidence='Prior practice score (do not grade on this): '+str(s.get('memory',{}).get(str(item['index']),'unknown'))
    else: evidence=hint
    return dict(evidence=evidence,events=t['events']+[dict(node='tool',action=name)])

def assess(t):
    return dict(result=review({**t['session'],'sources':t.get('sources',[]),
                              'tool_evidence':t.get('evidence',''),'semantic_match':t.get('semantic_match',0)},t['answer']))

def critic(t):
    s,item,(q,(_,hint))=current(t)
    score,note,follow=t['result']
    verdict='accept'
    if score and s['ai'] and t['answer']:
        try:
            audit=json.loads(local_ai.generate('Verify the draft feedback against the actual answer. Accept valid feedback. Retry if the score is unsupported. Revise if feedback invents claims. Return verdict and one reason as JSON.',
               dict(question=q,reference=hint,answer=t['answer'][:800],draft=dict(score=score,feedback=note))))
            verdict=audit.get('verdict','accept')
            if verdict not in ('accept','retry','revise'): verdict='accept'
        except Exception: verdict='revise'
    if verdict=='retry' and not t.get('retry'):
        return dict(retry=1,decision='retry',evidence='Reassess only what the answer states. '+hint,
                    events=t['events']+[dict(node='audit',action='retry')])
    if verdict!='accept':
        score=min(score,60)
        note='Review needed. Compare your answer with the reference: '+hint
        follow=q
    return dict(result=(score,note,follow),decision='finish',events=t['events']+[dict(node='audit',action=verdict)])

def timed(name,fn):
    @functools.wraps(fn)
    def run(t):
        start=time.perf_counter()
        with span(name):
            changes=fn(t)
        changes['events']=changes.get('events',t.get('events',[]))+[dict(node=name,ms=round(1000*(time.perf_counter()-start)))]
        return changes
    return run

def interviewer(t):
    s=t['session']
    item=s['items'][s['step']]
    score,note,follow=t['result']
    lab=s['track'].endswith(' Lab')
    mode='Code tests' if lab else 'AI review' if s['ai'] else 'Keyword coverage'
    item.update(answer=t['answer'],score=score,note=note,mode=mode,sources=t.get('sources',[]))
    s['step']+=1
    if not follow and s['ai'] and score<60 and t['answer']:
        follow='Try again with a specific example. '+item['q']
    if follow and len(s['items'])==5:
        s['items'].insert(s['step'],dict(index=item['index'],q=follow,follow=True))
    return dict(session=s)

def coach(t):
    s=t['session']
    s['score']=round(sum(x['score'] for x in s['items'])/s['step'])
    s['context']=[]
    if s['ai']:
        try:
            result=generate('Return JSON with plan, an array of three specific short daily exercises based on the weakest answers.',[dict(question=x['q'],score=x['score'],feedback=x['note']) for x in s['items']])
            tips=json.loads(result)['plan']
            if len(tips)==3 and all(isinstance(x,str) and len(x)>15 and not re.search(
                r'json|weakest answers|three exercises|return an array|provide the exercises',x,re.I
            ) for x in tips): s['tips']=tips
        except Exception:
            s['tips']=[]
        if not s.get('tips'):
            weakest=list(dict.fromkeys(x['index'] for x in sorted(s['items'],key=lambda x:x['score'])))[:3]
            s['tips']=['Practice with a concrete example: '+BANK[s['track']][i][0] for i in weakest]
    return dict(session=s)

graph=StateGraph(Turn)
for name,node in [('library',librarian),('researcher',researcher),('evaluator',assess),('critic',critic),
                  ('code_tests',assess),('interviewer',interviewer),('coach',coach)]:
    graph.add_node(name,timed(name,node))
graph.add_conditional_edges(START,lambda t:'code_tests' if t['session']['track'].endswith(' Lab') else 'library')
graph.add_conditional_edges('library',lambda t:'researcher' if t['session']['ai'] and t['answer'] else 'evaluator')
graph.add_edge('researcher','evaluator')
graph.add_conditional_edges('evaluator',lambda t:'critic' if t['session']['ai'] else 'interviewer')
graph.add_conditional_edges('critic',lambda t:'evaluator' if t['decision']=='retry' else 'interviewer')
graph.add_edge('code_tests','interviewer')
graph.add_conditional_edges('interviewer',lambda t:'coach' if t['session']['step']==len(t['session']['items']) else END)
graph.add_edge('coach',END)
pipeline=graph.compile()


import hashlib, math, re, json
from local_ai import generate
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

def retrieve(track,text):
    v=embed(text)
    distance=docs.c.embedding.cosine_distance(v) if pg else func.vec_distance_cosine(docs.c.embedding,v)
    with db.connect() as c:
        return [dict(r) for r in c.execute(select(docs.c.id,docs.c.body).where(
            docs.c.track==track).order_by(distance).limit(2)).mappings()]

def prepare(p):
    items=plan(p.track,p.resume,p.job)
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

def librarian(t):
    s=t['session']
    return dict(sources=retrieve(s['track'],s['items'][s['step']]['q']+' '+t['answer'][:300]))

def assess(t):
    return dict(result=review({**t['session'],'sources':t.get('sources',[])},t['answer']))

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
for name,node in [('library',librarian),('evaluator',assess),('code_tests',assess),('interviewer',interviewer),('coach',coach)]:
    graph.add_node(name,node)
graph.add_conditional_edges(START,lambda t:'code_tests' if t['session']['track'].endswith(' Lab') else 'library')
graph.add_edge('library','evaluator')
for source in ('code_tests','evaluator'): graph.add_edge(source,'interviewer')
graph.add_conditional_edges('interviewer',lambda t:'coach' if t['session']['step']==len(t['session']['items']) else END)
graph.add_edge('coach',END)
pipeline=graph.compile()

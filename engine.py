import re, json, sqlite3
from questions import QUESTIONS
from knowledge import EXTRA
from coding import LAB,run_python

# Each rubric consists of three groups of alternative terms and a study note.
BANK = {
"Python": list(zip(QUESTIONS, [
("mutable|change,immutable|cannot,example|tuple key|append", "Lists can change. Tuples are immutable and can serve as keys if their contents are hashable."),
("key,value,lookup|access|example", "Use key-value pairs for fast lookup, for example a user record indexed by ID."),
("exit|end|stop,value|result,caller|none", "Return exits the function and passes a value to the caller. Without a value it returns None."),
("__init__|initializer,__new__|create,attribute|state", "__new__ creates the instance and __init__ initializes its state."),
("blueprint|template,object|instance,method|attribute", "A class defines attributes and methods shared by its instances.")
])),
"Backend": [
("How would you prevent a retried checkout request from creating two orders?", ("idempoten|request id,unique|constraint,transaction|atomic", "Store an idempotency key under a unique constraint in the order transaction. Replay the stored result.")),
("A product page suddenly takes three seconds to load. Where do you start?", ("trace|profile|metric,query|database|sql,index|cache|p95", "Trace the slow path, inspect query plans, then measure p95 after the fix.")),
("How would you keep a product cache fresh?", ("invalidat|delete,ttl|expir,stale|consisten", "Invalidate on write and use a TTL to bound staleness.")),
("An email worker crashes mid-job. How do you recover?", ("retry|queue,ack|visibility,duplicate|idempoten", "Acknowledge after success, retry with backoff and deduplicate deliveries.")),
("How should a server protect a private document?", ("authenticat|identity,authoriz|owner|permission,deny|403|404", "Verify identity, enforce ownership on each access and deny unauthorized requests."))
],
"AI Engineering": [
("Your assistant invents facts about company policy. How would you improve it?", ("retriev|rag,source|cite|citation,abstain|refuse|uncertain", "Retrieve relevant policy text, cite evidence and abstain when it is missing.")),
("How would you evaluate retrieval separately from generation?", ("label|ground truth,recall|precision,top|rank|@k", "Label relevant passages and measure recall at k on held-out queries.")),
("How do you prevent a tool-using agent from looping?", ("limit|budget,repeat|duplicate,stop|exit|timeout", "Cap tool calls, detect repeated actions and stop with a clear status.")),
("Why can a model perform well in training but fail in production?", ("overfit|leak,shift|drift,validation|holdout|monitor", "Check leakage and overfitting on a holdout set, then monitor distribution drift.")),
("How would you reduce the latency of a chat assistant?", ("measure|profile|latency,cache|smaller,stream|token", "Measure time to first token, cache repeated work and stream a smaller model's output."))
],
"Behavioral": [
(q, ("situation|task|when|team,i |action|decided,result|improved|learned|%|reduced", "Describe the situation, your specific action and a measurable result or lesson."))
for q in ["Tell me about a disagreement with a teammate.", "Describe a deadline you missed.", "When did you take ownership of an unfamiliar problem?", "Tell me about feedback that changed your approach.", "Describe a project you are proud of."]]
}
for track,entries in EXTRA.items():
    BANK[track].extend((q,(keys,note)) for q,keys,note,_ in entries)
DATA = [[('Ada',90),('Sam',60),('Jo',80),('Tia',90)], [('Ali',79),('Ria',80),('May',98)]]
BANK["Python Lab"]=[(q,("",hint)) for q,arg,cases,hint in LAB]
BANK["SQL Lab"] = [(q, ("",hint)) for q,hint in [
("Return names scoring at least 80, in alphabetical order.", "Filter with WHERE score >= 80 and order by name."),
("Return the highest score as a single number.", "Use MAX(score)."),
("Return each score and its frequency, highest score first.", "Group by score, count rows and sort descending.")]]
def run_sql(query, i):
    with sqlite3.connect(":memory:", isolation_level=None) as db:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 32768)
        db.execute("create table candidates(name text, score integer)")
        passed = 0
        for n,rows in enumerate(DATA):
            db.set_authorizer(None)
            db.execute("delete from candidates")
            db.executemany("insert into candidates values (?,?)",rows)
            target = db.execute(["select name from candidates where score>=80 order by name","select max(score) from candidates","select score,count(*) from candidates group by score order by score desc"][i]).fetchall()
            def allow(op, table, col, *args):
                ok = op == sqlite3.SQLITE_SELECT or (op == sqlite3.SQLITE_READ and table == 'candidates') or (op == sqlite3.SQLITE_FUNCTION and col in ('count','max','min','sum','avg','round','lower','upper'))
                return sqlite3.SQLITE_OK if ok else sqlite3.SQLITE_DENY
            db.set_authorizer(allow)
            db.set_progress_handler(lambda:1, 30000)
            try:
                result = db.execute(query).fetchmany(20)
            except sqlite3.Error as e:
                return 0, str(e)
            if n == 0: preview = str(result)
            passed += result == target
        return passed*50, f"Output: {preview} · {passed}/2 datasets passed"

def plan(track, resume, job):
    def terms(s):
        return set(re.findall(r'[a-z]{4,}',s.lower()))
    def rank(i):
        q,(keys,note)=BANK[track][i]
        words=terms(q+ ' '+keys+' '+note)
        return len(words & terms(resume))+2*len(words & terms(job))
    order=list(range(len(BANK[track])))
    if not track.endswith(' Lab'): order.sort(key=rank,reverse=True)
    return [dict(index=i,q=BANK[track][i][0]) for i in order[:5]]

def review(s, answer):
    item=s['items'][s['step']]
    i=item['index']
    keys,hint=BANK[s['track']][i][1]
    if not answer: return 0, 'Skipped. '+hint, None
    if s['track'].endswith(' Lab'):
        score,note=(run_sql if s['track']=='SQL Lab' else run_python)(answer,i)
        return score,note+' · '+hint,None
    if s['ai']:
        import local_ai
        # A project example may mention multiple topics. Check the actual
        # answer against the intended rubric before accepting a model score.
        def matches(pattern):
            return sum(bool(re.search(r'\b('+k+')',answer.lower())) for k in pattern.split(','))
        original=BANK[s['track']][i][0]
        if re.fullmatch(r"(?:i (?:don.t|do not) know|idk|no idea|pass|skip|not sure)[.!? ]*",answer.strip(),re.I) or not re.search(r'[a-zA-Z]{2}',answer):
            return 0,'No substantive answer yet. '+hint,original
        if s['track']!='Behavioral' and matches(keys)==0 and any(
            matches(other)>=2 for _,(other,_) in BANK[s['track']]
        ):
            return 0,'Your answer matches a different topic. '+hint,original
        result=json.loads(local_ai.generate(
            'Evaluate the candidate answer against the reference. Give zero for unrelated answers. Return JSON with score (integer 0 to 100), feedback (one concrete improvement or strength) and followup (one related question if below 75, otherwise empty string).',
            dict(question=original,asked=item['q'],answer=answer[:1500],reference=hint,
                 study_notes=[r['body'] for r in s.get('sources',[])[:2]],tool_evidence=s.get('tool_evidence',''))))
        score=max(0,min(100,int(result['score'])))
        note=str(result['feedback']).strip()[:800]
        if s['track']!='Behavioral' and matches(keys)==0:
            terms=lambda text: set(re.findall(r'[a-z_]{4,}',text.lower()))-{'what','when','would','your','this','that','does','with','from','have','about'}
            if not terms(answer) & terms(original+' '+hint) and s.get('semantic_match',0)<0.48:
                return 0,'I could not connect the answer to the expected concepts. '+hint,original
            if score>60:
                return 50,'Check your explanation against this reference: '+hint,original
        if not note or re.search(r'\b(json|system prompt|candidate answer against)\b',note,re.I):
            note=hint
        return score,note,str(result.get('followup') or '')[:400] if score<75 else ''
    missing=[k.split('|')[0] for k in keys.split(',') if not re.search(r'\b('+k+')',answer.lower())]
    score=round(100*(3-len(missing))/3)
    follow=None
    if score<67:
        follow='Can you expand on your previous answer with a concrete example? '+item['q']
    return score,hint,follow

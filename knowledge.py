"""Curated extra questions, worked examples and hybrid retrieval."""
import re, math, os, logging
from functools import lru_cache
from pathlib import Path
from collections import Counter
from importlib.util import find_spec

EXTRA={
"Python":[
("How would you process a file larger than RAM?", "generator|iterator,yield|line,memory|lazy", "Stream lines with an iterator or generator. Yield one record at a time to keep memory bounded.", "Use a running count instead of building a list. Avoid readlines() for a large export."),
("Why does a default list sometimes retain values across calls?", "default,once|shared,none", "Python evaluates default arguments once. A mutable default is shared by later calls.", "Use None as a sentinel and construct a fresh list inside the function."),
("How does a context manager protect an open file?", "with,exit|close,exception|cleanup", "The with statement calls __exit__ for cleanup even when an exception leaves the block.", "Use with open(path) as f so the file descriptor closes if parsing fails."),
("Explain a shallow copy versus a deep copy.", "nested|inner,reference|shared,recursive|deepcopy", "A shallow copy shares nested references. A deep copy recursively duplicates nested mutable objects.", "Append to a nested list in a shallow copy and the original sees that change."),
("When would asyncio improve a Python service?", "await,io|i/o|network,event loop|concurr", "Await nonblocking network I/O to let the event loop schedule concurrent requests.", "Avoid blocking the event loop with CPU-heavy inference. Use a separate worker for that work.")],
"Backend":[
("How do you avoid losing updates when two people edit the same record?", "version|etag,compare|where|conditional,conflict|retry|409", "Use optimistic concurrency with a version in the update condition. Treat zero updated rows as a conflict.", "Return a conflict and allow the caller to reload the new version before retrying."),
("How does a database index affect reads and writes?", "lookup|read|scan,write|insert,storage|space", "An index speeds selective lookups at the cost of storage and extra work on writes.", "Compare the query plan before and after indexing a frequently filtered column."),
("How would you page through a large feed as new entries arrive?", "cursor|keyset,order|sort,unique|tie|id", "Use keyset pagination with a stable sort and a unique tie breaker.", "Pass the last timestamp and ID as the cursor. Request rows after that pair."),
("How do you protect a public API from sudden bursts?", "limit|bucket,quota|rate|refill,429|retry", "Apply a token bucket per client and return HTTP 429 when the quota runs out.", "Return Retry-After. Set capacity for bursts and a refill rate for sustained traffic."),
("What happens if a payment transfer fails halfway?", "transaction,rollback|atomic,commit|consisten", "Debit and credit in one database transaction and roll back both on failure.", "Commit only after both operations succeed. Use a ledger and reconciliation for external transfers.")],
"AI Engineering":[
("Why combine keyword and semantic search?", "keyword|lexical,semantic|vector,rank|fuse|merge", "Lexical matching finds exact identifiers while dense vectors find paraphrases. Fuse and rerank both.", "For a query about HTTP 429, retain exact error codes while matching related phrases about request throttling."),
("How would you split a handbook for retrieval?", "chunk|split,overlap|boundary,metadata|source", "Split at section boundaries with limited overlap. Keep the source and section metadata.", "Inspect chunks to ensure a policy exception stays with the rule it qualifies."),
("How should an agent call tools safely?", "schema|valid,allowlist|permission,confirm|approval|limit", "Validate argument schemas and grant only allowlisted operations with limited permissions.", "Require confirmation before consequential actions. Cap the number of calls."),
("What makes a prompt injection in a retrieved document risky?", "untrusted|data,instruction|prompt,permission|tool|isolat", "Treat retrieved text as untrusted data and isolate instructions from evidence.", "Enforce tool permissions in application code even if retrieved text tells the model to ignore its rules."),
("How would you choose between fine-tuning and retrieval?", "retriev|rag,behavior|style|format,update|facts|knowledge", "Use retrieval for changing facts. Consider fine-tuning for consistent behavior or format.", "Evaluate a held-out set after the knowledge base changes. Check both accuracy and source fidelity.")],
"Behavioral":[(q,"situation|task|team,i |action|decided,result|improved|learned|%|reduced",note,example) for q,note,example in [
("Tell me about a time your first solution failed.","Name your original assumption, the evidence against it and the change you made.","Explain how you verified the revised solution."),
("How did you resolve competing priorities?","State the decision criteria and who was affected.","Describe the trade-off and what happened after your decision."),
("Describe how you mentored someone.","State the learning goal, how you coached and the outcome.","Explain how you measured independent performance afterward."),
("When did you simplify a complex design?","Explain the original complexity and your personal contribution.","Compare one concrete metric before and after the change."),
("Describe a technical decision you explained to a nontechnical audience.","State what the audience needed and how you adapted the explanation.","Show how you checked understanding and enabled a decision.")]]
}
ROOT=Path(__file__).parent/'models'/'semantic'
MODEL=ROOT/'model_qint8_avx512.onnx'

def available():
    return MODEL.exists() and (ROOT/'tokenizer.json').exists() and find_spec('onnxruntime') and find_spec('tokenizers') and os.getenv('HIREMIND_LEXICAL')!='1'

@lru_cache(maxsize=1)
def encoder():
    import onnxruntime as ort
    from tokenizers import Tokenizer
    tok=Tokenizer.from_file(str(ROOT/'tokenizer.json'))
    tok.enable_truncation(max_length=256)
    tok.enable_padding(pad_id=0,pad_token='[PAD]')
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=2
    return tok,ort.InferenceSession(str(MODEL),opts,providers=['CPUExecutionProvider'])

def encode(texts):
    import numpy as np
    tok,model=encoder()
    batch=tok.encode_batch(texts)
    ids=np.array([e.ids for e in batch],dtype=np.int64)
    mask=np.array([e.attention_mask for e in batch],dtype=np.int64)
    feeds=dict(input_ids=ids,attention_mask=mask,token_type_ids=np.zeros_like(ids))
    hidden=model.run(None,{i.name:feeds[i.name] for i in model.get_inputs()})[0]
    vectors=(hidden*mask[:,:,None]).sum(1)/mask.sum(1,keepdims=True)
    return vectors/np.maximum(np.linalg.norm(vectors,axis=1,keepdims=True),1e-9)

def chunks(text,size=55,overlap=10):
    if not 0<=overlap<size: raise ValueError('Check chunk overlap')
    words=text.split()
    for start in range(0,len(words),size-overlap):
        yield ' '.join(words[start:start+size])
        if start+size>=len(words): break

def tokens(s):
    return set(re.findall(r'[a-z0-9_]{3,}',s.lower()))-set('the how you what for and are can that this does with would'.split())

@lru_cache(maxsize=12)
def corpus(track):
    from engine import BANK
    notes=[]
    for index,(q,(_,hint)) in enumerate(BANK[track]):
        extra=EXTRA.get(track,[])
        start=len(BANK[track])-len(extra)
        example=extra[index-start][3] if index>=start else ''
        for j,body in enumerate(chunks(hint+' '+example,28,6)):
            notes.append(dict(id=f'{track} / {index+1}',chunk=j+1,body=body,text=q+' '+body))
    return notes

@lru_cache(maxsize=12)
def vectors(track):
    return encode([r['text'] for r in corpus(track)])

def search(track,query,limit=3):
    rows=corpus(track)
    words=tokens(query)
    freq=Counter(w for r in rows for w in tokens(r['text']))
    weights={w:math.log(1+len(rows)/freq[w]) for w in words if freq[w]}
    lexical=[sum(weights.get(w,0) for w in tokens(r['text']))/(sum(weights.values()) or 1) for r in rows]
    semantic=None
    if available():
        try: semantic=vectors(track)@encode([query])[0]
        except Exception: logging.exception('MiniLM unavailable, using lexical retrieval')
    candidates=set(sorted(range(len(rows)),key=lexical.__getitem__,reverse=True)[:6])
    if semantic is not None:
        candidates.update(int(i) for i in semantic.argsort()[-6:])
    def score(i):
        return lexical[i] if semantic is None else .7*float(semantic[i])+.3*lexical[i]
    hits=[]
    for i in sorted(candidates,key=lambda i:(-score(i),i)):
        row=rows[i]
        if any(h['id']==row['id'] for h in hits): continue
        hits.append(dict(id=row['id'],body=row['body'],chunk=row['chunk'],relevance=round(score(i),4),
                         method='MiniLM + lexical' if semantic is not None else 'lexical'))
        if len(hits)==limit: break
    return hits

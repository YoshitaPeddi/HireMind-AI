"""Small fixed retrieval benchmark. No paid evaluation provider or user data."""
import knowledge,engine
CASES=[
('Python','constructor initializes state when an instance is created',4),
('Python','mapping a customer ID to its record',2),
('Python','iterate over a huge log without loading it all into memory',6),
('Python','shared default arguments in repeated calls',7),
('Backend','same checkout is sent twice after a timeout',1),
('Backend','a cache serves outdated information after an edit',3),
('Backend','paginating a timeline with a cursor',8),
('Backend','throttle excessive requests and handle HTTP 429',9),
('AI Engineering','compare retrieval recall for labeled passages',2),
('AI Engineering','stop repeated actions in a loop',3),
('AI Engineering','chunk overlap and document metadata',7),
('AI Engineering','malicious instructions inside knowledge documents',9)]

def benchmark():
    ranks=[]
    for track,q,n in CASES:
        hits=knowledge.search(track,q)
        ids=[h['id'] for h in hits]
        key=f'{track} / {n}'
        rank=ids.index(key)+1 if key in ids else 0
        print(key,rank or 'miss',hits[0]['method'])
        if knowledge.available(): assert hits[0]['method'].startswith('MiniLM')
        ranks.append(rank)
    recall=sum(bool(r) for r in ranks)/len(ranks)
    mrr=sum(1/r for r in ranks if r)/len(ranks)
    print(f'Recall@3={recall:.3f} MRR@3={mrr:.3f}')
    assert recall>=.75
if __name__=='__main__': benchmark()

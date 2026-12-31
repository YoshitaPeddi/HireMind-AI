"""Isolated agent routing, checkpoint recovery and optional Redis integration."""
import os,json,tempfile,sys
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from contextlib import nullcontext

def check():
    import storage, workflow, jobs, knowledge
    storage.init()
    workflow.seed()
    s=dict(id='demo',track='Python',items=workflow.plan('Python','',''),memory={},step=0,ai=True,score=None)
    decisions=iter(['retry','accept'])
    def model(prompt,data):
        if 'tools' in data: return json.dumps(dict(tool='lookup',query='immutable tuple'))
        if 'draft' in data: return json.dumps(dict(verdict=next(decisions),reason='verify'))
        return json.dumps(dict(score=85,feedback='Correct distinction.',followup=''))
    with patch('local_ai.generate',side_effect=model):
        s,checkpoint=jobs.evaluate(s,'A list is mutable but a tuple is immutable.',None)
        trace=s['items'][0]['trace']
        assert [x['node'] for x in trace].count('critic')==2
        assert any(x.get('action')=='lookup' for x in trace)
        assert checkpoint
    s['ai']=False
    if jobs.queue:
        from celery.contrib.testing.worker import start_worker
        ctx=start_worker(jobs.queue,pool='solo',perform_ping_check=False)
    else: ctx=nullcontext()
    with ctx:
        s,second=jobs.dispatch(s,'key value lookup',checkpoint)
    assert s['step']==2 and second and s['items'][1]['score']==100
    assert s['items'][0]['trace']==trace
    assert workflow.prepare(SimpleNamespace(track='Python',resume='',job='',ai=False),{'4':20})[0]['index']==4
    assert list(knowledge.chunks('a b c d e',3,1))==['a b c','c d e']
    storage.db.dispose()
    print('Tool call, bounded critique, checkpoint resume, memory and chunking passed.', 'Celery enabled' if jobs.queue else 'Inline mode')

if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        os.environ['DATABASE_URL']='sqlite:///'+str(Path(tmp)/'agents.db')
        check()

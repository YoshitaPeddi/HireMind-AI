"""Optional real CPU test. Uses no network or personal data."""
import time
from types import SimpleNamespace
import os,tempfile
from pathlib import Path

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        os.environ['DATABASE_URL']='sqlite:///'+str(Path(tmp)/'demo.db')
        import storage,workflow
        storage.init()
        workflow.seed()
        start=time.monotonic()
        p=SimpleNamespace(track='Python',ai=True,resume='Built a Python address book using a dictionary.',job='Python developer')
        items=workflow.prepare(p)
        print('questions:',items,flush=True)
        s=dict(track=p.track,items=items,ai=True,step=0,context=[])
        answer=workflow.BANK[p.track][items[0]['index']][1][1]
        s=workflow.pipeline.invoke(dict(session=s,answer=answer))['session']
        print('feedback:',s['items'][0],flush=True)
        assert 0<=s['items'][0]['score']<=100 and s['items'][0]['note']
        while s['step']<len(s['items']):
            s=workflow.pipeline.invoke(dict(session=s,answer=''))['session']
        print('plan:',s.get('tips'),'seconds:',int(time.monotonic()-start))
        assert s.get('tips')
        storage.db.dispose()

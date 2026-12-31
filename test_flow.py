"""Run directly. Use --pg for the optional embedded PostgreSQL test."""
import os,sys,tempfile,json
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient

def check():
    with TestClient(server.app) as a,TestClient(server.app) as b:
        a.get('/api/home')
        b.get('/api/home')
        sid=a.post('/api/start',json={'track':'Python'}).json()['id']
        path='/api/session/'+sid+'/answer'
        payload=dict(step=0,answer='mutable immutable example')
        assert b.post(path,json=payload).status_code==404
        assert b.get('/api/home').json()['sessions']==[]
        assert a.post(path,json=payload).json()['items'][0]['sources']
        assert a.post(path,json=payload).status_code==409
        with patch('local_ai.ready',return_value=True),patch('workflow.generate') as agent,patch('local_ai.generate') as model:
            agent.side_effect=[json.dumps(dict(questions=['Question '+str(i) for i in range(5)])),json.dumps(dict(plan=['one','two','three']))]
            model.return_value=json.dumps(dict(score=40,feedback='Try an example.',followup='Explain?'))
            s=a.post('/api/start',json=dict(track='Backend',ai=True,job='API')).json()
            for i in range(6):
                reference=server.BANK['Backend'][s['items'][i]['index']][1][1]
                s=a.post('/api/session/'+s['id']+'/answer',json=dict(step=i,answer=reference)).json()
            assert s['score']==40 and len(s['tips'])==3 and 'context' not in s
        print('Isolation, stale submission, retrieval and simulated AI flow passed.')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        pg=None
        if '--pg' in sys.argv:
            import pgserver
            pg=pgserver.get_server(Path(folder)/'postgres')
            os.environ['DATABASE_URL']=pg.get_uri()
        else:
            os.environ['DATABASE_URL']='sqlite:///'+str(Path(folder)/'test.sqlite3')
        import server
        try: check()
        finally:
            if pg: pg.cleanup()

import local_ai
import io,json,os,uuid
from datetime import datetime,timezone
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request, Response, Depends
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from pypdf import PdfReader
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse
from sqlalchemy import select
from engine import BANK,run_sql,run_python
from storage import db,runs,member,account,ROOT,init,users
from workflow import prepare,pipeline,seed

@asynccontextmanager
async def lifespan(app):
    init()
    seed()
    yield
    db.dispose()

app=FastAPI(title='HireMind',lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=os.getenv('ALLOWED_HOSTS','127.0.0.1,localhost,testserver').split(','))

@app.middleware("http")
async def local_only(req:Request,call_next):
    if req.headers.get('origin') not in (None,str(req.base_url).rstrip('/'),os.getenv('PUBLIC_ORIGIN')):
        return JSONResponse({'detail':'Invalid origin'},403)
    res=await call_next(req)
    res.headers['Cache-Control']='no-store'
    res.headers['X-Frame-Options']='DENY'
    return res

class Login(BaseModel):
    name:str=Field('',max_length=30)
    password:str=Field('',max_length=128)

@app.post('/api/account/{action}')
def auth(action:str,p:Login,request:Request,response:Response,user=Depends(member)):
    return account(action,p,user,request,response)

@app.post('/api/focus/{track}')
def focus(track:str,user=Depends(member)):
    if track not in BANK: raise HTTPException(400,'Unknown track')
    with db.begin() as c:
        c.execute(users.update().where(users.c.id==user['id']).values(focus=track))
    return {'ok':True}

@app.get('/health')
def health():
    with db.connect() as c: c.execute(select(1))
    return {'status':'ready'}

class Setup(BaseModel):
    track:str
    resume:str=Field('',max_length=10000)
    job:str=Field('',max_length=6000)
    ai:bool=False

class Answer(BaseModel):
    step:int
    answer:str=Field(max_length=4000)

def public(s):
    return {k:v for k,v in s.items() if k!='context'}

@app.get('/api/home')
def home(user=Depends(member)):
    with db.connect() as c:
        sessions=[public(json.loads(r[0])) for r in c.execute(select(runs.c.data).where(runs.c.owner==user['id']).order_by(runs.c.created.desc()))]
    return dict(name=user['name'],focus=user['focus'],tracks=list(BANK),sessions=sessions,ai=local_ai.ready())

@app.post('/api/pdf')
async def extract(request:Request):
    body=await request.body()
    if len(body)>3000000: raise HTTPException(413,'Choose a PDF under 3 MB.')
    try:
        reader=PdfReader(io.BytesIO(body))
        content=' '.join(page.extract_text() or '' for page in reader.pages[:4]).strip()
        if content: return {'text':content[:10000]}
    except Exception:
        pass
    raise HTTPException(400,'Could not read text. Paste it instead.')

@app.post('/api/start')
def start(p:Setup,user=Depends(member)):
    if p.track not in BANK: raise HTTPException(400,'Unknown track')
    if p.ai and not local_ai.ready(): raise HTTPException(400,'Local model unavailable')
    try:
        items=prepare(p)
    except Exception:
        raise HTTPException(502,'Question generation failed. Retry or turn off AI feedback.')
    s=dict(id=uuid.uuid4().hex,date=datetime.now(timezone.utc).isoformat(),track=p.track,
           items=items,step=0,score=None,ai=p.ai and not p.track.endswith(' Lab'),
           context=[])
    with db.begin() as c:
        c.execute(runs.insert().values(id=s['id'],owner=user['id'],step=0,created=s['date'],data=json.dumps(s)))
    return public(s)

@app.delete('/api/session/{sid}')
def delete(sid:str,user=Depends(member)):
    with db.begin() as c:
        c.execute(runs.delete().where(runs.c.id==sid,runs.c.owner==user['id']))
    return {'ok':True}

@app.post('/api/session/{sid}/{action}')
def submit(sid:str,action:str,p:Answer,user=Depends(member)):
    match=(runs.c.id==sid)&(runs.c.owner==user['id'])
    with db.connect() as c:
        row=c.scalar(select(runs.c.data).where(match))
    if not row: raise HTTPException(404,'Session missing')
    s=json.loads(row)
    if s['step']!=p.step or s['score'] is not None: raise HTTPException(409,'Refresh to load the latest session.')
    item=s['items'][p.step]
    a=p.answer.strip()
    if action=='run' and s['track'].endswith(' Lab'):
        return dict(output=(run_sql if s["track"]=="SQL Lab" else run_python)(a,item['index'])[1])
    if action=='local':
        s.update(ai=False,context=[])
    elif action!='answer': raise HTTPException(400,'Unknown action')
    try:
        s=pipeline.invoke(dict(session=s,answer=a))['session']
    except Exception:
        if not s['ai']: raise
        raise HTTPException(502,'AI review unavailable. Retry or switch to local feedback.')
    with db.begin() as c:
        if not c.execute(runs.update().where(match,runs.c.step==p.step).values(data=json.dumps(s),step=s['step'])).rowcount:
            raise HTTPException(409,'Session changed. Refresh.')
    return public(s)

app.mount('/',StaticFiles(directory=ROOT/'web',html=True))

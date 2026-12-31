import hashlib, os, secrets, time, re
from pathlib import Path
from dotenv import load_dotenv
from fastapi import HTTPException, Request, Response
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from sqlalchemy import (create_engine, MetaData, Table, Column, String, Text, Integer,
                        Float, ForeignKey, select, event, LargeBinary, delete)
from sqlalchemy.exc import IntegrityError
from pgvector.sqlalchemy import Vector
import sqlite_vec

ROOT=Path(__file__).parent
load_dotenv(ROOT/'.env')
url=os.getenv('DATABASE_URL') or 'sqlite:///'+str(ROOT/'practice.sqlite3')
if url.startswith(('postgres://','postgresql://')):
    url='postgresql+psycopg://'+url.split('://',1)[1]
pg=url.startswith('postgresql')
db=create_engine(url,pool_pre_ping=True)
if not pg:
    @event.listens_for(db,'connect')
    def load_vec(conn,_):
        conn.enable_load_extension(True)
        sqlite_vec.load(conn)
        conn.enable_load_extension(False)
        conn.execute('PRAGMA foreign_keys=ON')
meta=MetaData()
users=Table('members',meta,Column('id',String,primary_key=True),Column('name',String,unique=True),
            Column('password',Text),Column('focus',String,default='Python'))
tokens=Table('logins',meta,Column('digest',String,primary_key=True),
             Column('owner',ForeignKey('members.id')),Column('expires',Float))
runs=Table('interviews',meta,Column('id',String,primary_key=True),
           Column('owner',ForeignKey('members.id'),index=True),Column('step',Integer),
           Column('created',String),Column('data',Text))
checkpoints=Table('agent_checkpoints',meta,Column('id',ForeignKey('interviews.id'),primary_key=True),Column('state',Text))
docs=Table('knowledge',meta,Column('id',String,primary_key=True),Column('track',String),
           Column('body',Text),Column('embedding',Vector(256) if pg else LargeBinary))
hasher=PasswordHasher()
secure=os.getenv('SECURE_COOKIE')=='1'

def init():
    with db.begin() as c:
        if pg: c.exec_driver_sql('CREATE EXTENSION IF NOT EXISTS vector')
        meta.create_all(c)

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def issue(c,response,uid):
    token=secrets.token_urlsafe(32)
    c.execute(delete(tokens).where(tokens.c.expires<time.time()))
    c.execute(tokens.insert().values(digest=digest(token),owner=uid,expires=time.time()+2592000))
    response.set_cookie('hm',token,max_age=2592000,httponly=True,samesite='lax',secure=secure)

def member(request:Request,response:Response):
    with db.begin() as c:
        row=c.execute(select(users).join(tokens).where(tokens.c.digest==digest(request.cookies.get('hm','')),
            tokens.c.expires>time.time())).mappings().first()
        if not row:
            if request.url.path!='/api/home':
                raise HTTPException(401,'Refresh the page to start a new session.')
            uid=secrets.token_hex(16)
            c.execute(users.insert().values(id=uid))
            issue(c,response,uid)
            return dict(id=uid,name=None,focus='Python')
        return dict(row)

def account(action,p,user,req,response):
    name=p.name.strip().lower()
    with db.begin() as c:
        if action=='register':
            if user['name'] or not re.fullmatch('[a-z0-9_-]{3,30}',name) or len(p.password)<10:
                raise HTTPException(400,'Choose a 3–30 character username and at least 10 password characters.')
            try:
                c.execute(users.update().where(users.c.id==user['id']).values(name=name,password=hasher.hash(p.password)))
            except IntegrityError:
                raise HTTPException(409,'Username already in use.')
            uid=user['id']
        elif action=='login':
            target=c.execute(select(users).where(users.c.name==name)).mappings().first()
            try:
                if not target or not hasher.verify(target['password'],p.password):
                    raise HTTPException(401,'Check your username and password.')
            except VerificationError:
                raise HTTPException(401,'Check your username and password.')
            uid=target['id']
        elif action=='logout':
            uid=None
        else:
            raise HTTPException(400,'Invalid action')
        c.execute(delete(tokens).where(tokens.c.digest==digest(req.cookies.get('hm',''))))
        if uid: issue(c,response,uid)
        else: response.delete_cookie('hm')
    return {'ok':True}

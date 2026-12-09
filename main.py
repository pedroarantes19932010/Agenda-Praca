"""Agenda da Praça: API and static front end."""
import os, json, hashlib, secrets, time, csv, io, re
from pathlib import Path
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from urllib.request import Request, urlopen
from urllib.error import URLError
from fastapi import FastAPI, HTTPException, Request as WebRequest, Response, Depends
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import create_engine, String, Integer, JSON, Boolean, select, UniqueConstraint, delete, text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session
from sqlalchemy.exc import IntegrityError
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from abuse_protection import AbuseProtection
from production_security import production_mode, SecurityHeaders
from pilot_access import PilotAccess, validate_pilot_password

ROOT=Path(__file__).resolve().parent
URL=os.getenv('DATABASE_URL',f'sqlite:///{ROOT / "agenda.db"}')
if URL.startswith('postgres://'): URL=URL.replace('postgres://','postgresql+psycopg://',1)
if URL.startswith('postgresql://'): URL=URL.replace('postgresql://','postgresql+psycopg://',1)
PRODUCTION=production_mode(os.getenv('APP_ENV','development'),URL,os.getenv('COOKIE_SECURE','0'))
PILOT_PASSWORD=validate_pilot_password(PRODUCTION,os.getenv('PILOT_ACCESS_PASSWORD',''))
engine=create_engine(URL,connect_args={'check_same_thread':False} if URL.startswith('sqlite') else {},pool_pre_ping=True)
ph=PasswordHasher(); COOKIE='praca_session'; TTL=7*86400
SUPA_URL=os.getenv('SUPABASE_URL','').rstrip('/'); SUPA_KEY=os.getenv('SUPABASE_ANON_KEY',''); SUPA=bool(SUPA_URL and SUPA_KEY)
class Base(DeclarativeBase): pass
class User(Base):
    __tablename__='users'
    id:Mapped[int]=mapped_column(primary_key=True)
    name:Mapped[str]=mapped_column(String(80)); email:Mapped[str]=mapped_column(String(254),unique=True)
    password:Mapped[str]=mapped_column(String(512)); admin:Mapped[bool]=mapped_column(Boolean,default=False)
class SessionToken(Base):
    __tablename__='sessions'
    token:Mapped[str]=mapped_column(String(64),primary_key=True); user_id:Mapped[int]=mapped_column(Integer,index=True); expires:Mapped[int]=mapped_column(Integer)
class Activity(Base):
    __tablename__='activities'
    id:Mapped[int]=mapped_column(primary_key=True); data:Mapped[dict]=mapped_column(JSON)
class Entry(Base):
    __tablename__='entries'
    id:Mapped[int]=mapped_column(primary_key=True); kind:Mapped[str]=mapped_column(String(20),index=True)
    user_id:Mapped[int|None]=mapped_column(Integer,nullable=True); activity_id:Mapped[int|None]=mapped_column(Integer,nullable=True)
    data:Mapped[dict]=mapped_column(JSON); status:Mapped[str]=mapped_column(String(20),default='pending'); created:Mapped[str]=mapped_column(String(40))
    __table_args__=(UniqueConstraint('kind','user_id','activity_id',name='unique_interest'),)

def init():
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        if not db.scalar(select(Activity.id).limit(1)):
            for row in json.loads((ROOT/'seed.json').read_text(encoding='utf-8')): db.add(Activity(id=row['id'],data={k:v for k,v in row.items() if k!='id'}))
            db.flush()
            if engine.dialect.name == 'postgresql':
                db.execute(text("SELECT setval(pg_get_serial_sequence('activities', 'id'), COALESCE(MAX(id), 1)) FROM activities"))
        db.commit()
@asynccontextmanager
async def lifespan(app):
    init(); yield
app=FastAPI(title='Agenda da Praça', lifespan=lifespan, docs_url=None if PRODUCTION else '/docs', redoc_url=None if PRODUCTION else '/redoc', openapi_url=None if PRODUCTION else '/openapi.json')
app.add_middleware(AbuseProtection)
if PRODUCTION:
    app.add_middleware(PilotAccess,password=PILOT_PASSWORD)
app.add_middleware(SecurityHeaders,production=PRODUCTION)
@app.get('/healthz',include_in_schema=False)
def healthz(): return {'status':'ok'}
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
@app.get('/',include_in_schema=False)
def home(): return FileResponse(ROOT/'static/index.html')
def get_db():
    with Session(engine) as db: yield db
DB=Depends(get_db)
@app.get("/api/health")
def health(db:Session=DB):
    db.execute(text("SELECT 1"))
    return {"status":"ok","version":"22","database":"sqlite" if URL.startswith("sqlite") else "postgresql"}
def digest(x): return hashlib.sha256(x.encode()).hexdigest()
def clean(s): return s.strip()
def current(req:WebRequest,db:Session):
    tok=req.cookies.get(COOKIE)
    if not tok:return None
    row=db.get(SessionToken,digest(tok))
    return db.get(User,row.user_id) if row and row.expires>time.time() else None
def require(req:WebRequest,db:Session):
    u=current(req,db)
    if not u: raise HTTPException(401,'Entre na sua conta para continuar.')
    return u
def admin(req:WebRequest,db:Session):
    u=require(req,db)
    if not u.admin: raise HTTPException(403,'Acesso exclusivo da administração.')
    return u
def sign_in(res,db,u):
    token=secrets.token_urlsafe(32);db.add(SessionToken(token=digest(token),user_id=u.id,expires=int(time.time())+TTL));db.commit()
    res.set_cookie(COOKIE,token,max_age=TTL,httponly=True,samesite='strict',secure=os.getenv('COOKIE_SECURE','0')=='1',path='/')
    return {'name':u.name,'email':u.email,'admin':u.admin}
class Login(BaseModel):
    email:str=Field(min_length=3,max_length=254); password:str=Field(min_length=1,max_length=128)
    @field_validator('email')
    @classmethod
    def valid_email(cls,v):
        v=v.strip().lower()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',v): raise ValueError('E-mail inválido')
        return v
class Register(Login):
    name:str=Field(min_length=2,max_length=80);password:str=Field(min_length=10,max_length=128)
class Token(BaseModel): token:str=Field(min_length=20,max_length=8192)
@app.get('/api/config')
def config():return {'supabase':SUPA,'url':SUPA_URL if SUPA else '', 'key':SUPA_KEY if SUPA else ''}
@app.post('/api/register')
def register(p:Register,res:Response,db:Session=DB):
    if SUPA:raise HTTPException(400,'Use o cadastro Supabase configurado.')
    u=User(name=clean(p.name),email=p.email,password=ph.hash(p.password),admin=False);db.add(u)
    try:db.commit()
    except IntegrityError:db.rollback();raise HTTPException(409,'E-mail indisponível.')
    return sign_in(res,db,u)
@app.post('/api/login')
def login(p:Login,res:Response,db:Session=DB):
    if SUPA:raise HTTPException(400,'Use o login Supabase configurado.')
    u=db.scalar(select(User).where(User.email==p.email))
    try:ok=bool(u and ph.verify(u.password,p.password))
    except VerificationError:ok=False
    if not ok:raise HTTPException(401,'E-mail ou senha inválidos.')
    return sign_in(res,db,u)
@app.post('/api/supabase/session')
def supabase_session(p:Token,res:Response,db:Session=DB):
    if not SUPA:raise HTTPException(400,'Supabase não configurado.')
    try:
        req=Request(SUPA_URL+'/auth/v1/user',headers={'apikey':SUPA_KEY,'Authorization':'Bearer '+p.token})
        with urlopen(req,timeout=8) as r: info=json.load(r)
    except (URLError,ValueError):raise HTTPException(401,'Sessão Supabase inválida ou indisponível.')
    if not info.get('email') or not info.get('email_confirmed_at'):raise HTTPException(401,'Confirme seu e-mail primeiro.')
    email=info['email'].lower();u=db.scalar(select(User).where(User.email==email))
    if not u:
        u=User(name=str(info.get('user_metadata',{}).get('name') or email.split('@')[0])[:80],email=email,password='external',admin=False);db.add(u);db.commit()
    return sign_in(res,db,u)
@app.get('/api/me')
def me(req:WebRequest,db:Session=DB):
    u=current(req,db);return {'name':u.name,'email':u.email,'admin':u.admin} if u else None
@app.post('/api/logout')
def logout(req:WebRequest,res:Response,db:Session=DB):
    tok=req.cookies.get(COOKIE)
    if tok:db.execute(delete(SessionToken).where(SessionToken.token==digest(tok)));db.commit()
    res.delete_cookie(COOKIE,path='/',httponly=True,samesite='strict',secure=os.getenv('COOKIE_SECURE','0')=='1');return {'ok':True}
class ActivityIn(BaseModel):
    title:str=Field(min_length=2,max_length=120); category:str; label:str=Field(max_length=50);icon:str=Field(max_length=12)
    contact:str=Field(max_length=240);phone:str=Field(pattern=r'^\d{10,11}$');whatsapp:bool=False
    days:list[int]=Field(min_length=1,max_length=7);start:str=Field(pattern=r'^([01]\d|2[0-3]):[0-5]\d$');end:str=Field(pattern=r'^([01]\d|2[0-3]):[0-5]\d$')
    location:str=Field(max_length=200);capacity:int|None=Field(default=None,ge=1,le=10000);description:str=Field(default='',max_length=1500)
    image:str='';alt:str=Field(default='',max_length=200);keywords:str=Field(default='',max_length=400);status:str=Field(max_length=100);active:bool=True
    @model_validator(mode='after')
    def valid(self):
        if self.category not in {'cultura','esporte','bem-estar','animais','feira','outra'} or any(d not in range(7) for d in self.days) or len(set(self.days))!=len(self.days) or self.start>=self.end:raise ValueError('Categoria, dias ou horário inválidos')
        if self.image and not re.fullmatch(r'/static/img/foto-\d+\.webp',self.image):raise ValueError('Imagem inválida')
        return self

def interest_counts(db, *, activity_id=None, status=None):
    stmt = (
        select(Entry.activity_id, Entry.status, func.count())
        .where(Entry.kind == 'interest')
        .group_by(Entry.activity_id, Entry.status)
    )
    if activity_id is not None:
        stmt = stmt.where(Entry.activity_id == activity_id)
    if status is not None:
        stmt = stmt.where(Entry.status == status)
    return {(aid, state): count for aid, state, count in db.execute(stmt)}

def activity_view(a, db, counts=None):
    data = a.data.copy()
    capacity = data.get('capacity')
    available = None
    if capacity is not None:
        if counts is None:
            counts = interest_counts(db, activity_id=a.id, status='approved')
        available = max(0, capacity - counts.get((a.id, 'approved'), 0))
    return {'id': a.id, **data, 'available': available}

def activity_list(db, *, include_inactive=False):
    counts = interest_counts(db, status='approved')
    return [
        activity_view(activity, db, counts)
        for activity in db.scalars(select(Activity).order_by(Activity.id))
        if include_inactive or activity.data.get('active')
    ]

@app.get('/api/activities')
def activities(db:Session=DB):
    return activity_list(db)

@app.get('/api/admin/activities')
def all_activities(req:WebRequest,db:Session=DB):
    admin(req,db)
    return activity_list(db, include_inactive=True)
@app.post('/api/admin/activities')
def create_activity(p:ActivityIn,req:WebRequest,db:Session=DB):
    admin(req,db);a=Activity(data=p.model_dump());db.add(a);db.commit();return activity_view(a,db)
@app.put('/api/admin/activities/{aid}')
def edit_activity(aid:int,p:ActivityIn,req:WebRequest,db:Session=DB):
    admin(req,db);a=db.get(Activity,aid)
    if not a:raise HTTPException(404,'Atividade não encontrada.')
    a.data=p.model_dump();db.commit();return activity_view(a,db)
class Suggestion(BaseModel):
    nome:str=Field(min_length=2,max_length=100);contato:str=Field(min_length=3,max_length=120);grupo:str=Field(default='',max_length=120);atividade:str=Field(min_length=2,max_length=120);categoria:str=Field(max_length=50);publico:str=Field(max_length=120);local:str=Field(max_length=200);dias:str=Field(max_length=120);inicio:str=Field(pattern=r'^([01]\d|2[0-3]):[0-5]\d$');fim:str=Field(pattern=r'^([01]\d|2[0-3]):[0-5]\d$');custo:str=Field(max_length=50);descricao:str=Field(default='',max_length=600);autorizacao:bool
class Comment(BaseModel):body:str=Field(min_length=2,max_length=1000)
class Post(BaseModel):category:str=Field(max_length=50);title:str=Field(min_length=2,max_length=120);body:str=Field(min_length=2,max_length=1500)
class Interest(BaseModel):consent:bool
class Decision(BaseModel):status:str

def add_entry(db,kind,data,u=None,aid=None):
    e=Entry(kind=kind,data=data,user_id=u.id if u else None,activity_id=aid,status='pending',created=datetime.now(timezone.utc).isoformat());db.add(e)
    try:db.commit()
    except IntegrityError:db.rollback();raise HTTPException(409,'Você já enviou interesse nesta atividade.')
    return {'id':e.id,'status':e.status}
@app.post('/api/suggestions')
def suggestion(p:Suggestion,req:WebRequest,db:Session=DB):
    if not p.autorizacao or p.inicio>=p.fim:raise HTTPException(400,'Confira a autorização e os horários.')
    return add_entry(db,'suggestion',p.model_dump(),current(req,db))
@app.post('/api/comments')
def comment(p:Comment,req:WebRequest,db:Session=DB):return add_entry(db,'comment',{'body':clean(p.body)},require(req,db))
@app.post('/api/posts')
def post(p:Post,req:WebRequest,db:Session=DB):return add_entry(db,'post',p.model_dump(),require(req,db))
@app.post('/api/activities/{aid}/interest')
def interest(aid:int,p:Interest,req:WebRequest,db:Session=DB):
    u=require(req,db);a=db.get(Activity,aid)
    if not a or not a.data.get('active'):raise HTTPException(404,'Atividade indisponível.')
    if not p.consent:raise HTTPException(400,'Autorize o contato.')
    if activity_view(a,db)['available']==0:raise HTTPException(409,'Sem vagas disponíveis.')
    return add_entry(db,'interest',{'consent':True},u,aid)
def public_entries(db,kind):
    result=[]
    for e in db.scalars(select(Entry).where(Entry.kind==kind,Entry.status=='approved').order_by(Entry.id.desc())):
        u=db.get(User,e.user_id) if e.user_id else None
        result.append({'id':e.id,**e.data,'author':u.name if u else 'Comunidade','created':e.created})
    return result
@app.get('/api/comments')
def comments(db:Session=DB):return public_entries(db,'comment')
@app.get('/api/posts')
def posts(db:Session=DB):return public_entries(db,'post')
@app.get('/api/my-interests')
def my_interests(req:WebRequest,db:Session=DB):
    u=require(req,db);return [{'id':e.id,'activity':a.data['title'] if (a:=db.get(Activity,e.activity_id)) else 'Atividade', 'status':e.status} for e in db.scalars(select(Entry).where(Entry.user_id==u.id,Entry.kind=='interest'))]
@app.get('/api/admin/queue')
def queue(req:WebRequest,db:Session=DB):
    admin(req,db);out=[]
    for e in db.scalars(select(Entry).order_by(Entry.id.desc())):
        u=db.get(User,e.user_id) if e.user_id else None;a=db.get(Activity,e.activity_id) if e.activity_id else None
        out.append({'id':e.id,'kind':e.kind,'status':e.status,'data':e.data,'created':e.created,'user':u.name if u else None,'email':u.email if u else None,'activity':a.data['title'] if a else None})
    return out
@app.patch('/api/admin/queue/{eid}')
def decide(eid:int,p:Decision,req:WebRequest,db:Session=DB):
    admin(req,db);e=db.get(Entry,eid)
    if not e:raise HTTPException(404,'Registro não encontrado.')
    if p.status not in {'approved','rejected','pending'}:raise HTTPException(400,'Status inválido.')
    if e.kind=='interest' and p.status=='approved' and e.status!='approved':
        a=db.scalar(select(Activity).where(Activity.id==e.activity_id).with_for_update())
        if not a or not a.data.get('active') or activity_view(a,db)['available']==0:raise HTTPException(409,'Atividade indisponível ou sem vagas.')
    e.status=p.status;db.commit();return {'ok':True}
@app.get('/api/admin/analytics.csv')
def analytics(req:WebRequest,db:Session=DB):
    admin(req,db);buf=io.StringIO();w=csv.writer(buf);w.writerow(['atividade_id','categoria','capacidade','interesses_pendentes','interesses_aprovados','interesses_recusados'])
    counts = interest_counts(db)
    for a in db.scalars(select(Activity).order_by(Activity.id)):
        w.writerow([
            a.id,
            a.data['category'],
            a.data.get('capacity'),
            *(counts.get((a.id, status), 0) for status in ('pending', 'approved', 'rejected')),
        ])
    return Response('\ufeff'+buf.getvalue(),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename=indicadores.csv','Cache-Control':'no-store'})

# Dataset fictício separado: nunca grava inscrições nem altera capacidades reais.
@app.get('/api/admin/analytics-demo.csv')
def analytics_demo(req:WebRequest,db:Session=DB):
    admin(req,db)
    rows = [
        (1,'cultura',24,7,18,3),
        (2,'animais',18,5,12,2),
        (3,'esporte',30,10,24,4),
        (4,'bem-estar',25,6,17,2),
        (5,'bem-estar',32,12,27,5),
        (6,'bem-estar',20,4,15,1),
        (7,'feira',None,9,31,2),
    ]
    buf=io.StringIO()
    w=csv.writer(buf)
    w.writerow(['atividade_id','categoria','capacidade','interesses_pendentes','interesses_aprovados','interesses_recusados','origem'])
    w.writerows([*row,'SIMULADO'] for row in rows)
    return Response('\ufeff'+buf.getvalue(),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename=indicadores_demonstracao.csv','Cache-Control':'no-store'})

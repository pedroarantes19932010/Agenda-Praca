import os,tempfile
from pathlib import Path
os.environ['DATABASE_URL']='sqlite:///'+str(Path(tempfile.mkdtemp())/'test.db')
os.environ['COOKIE_SECURE']='0'
os.environ.pop('SUPABASE_URL',None);os.environ.pop('SUPABASE_ANON_KEY',None)
from main import app,engine,User,ph
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

def test_complete_flow():
    with TestClient(app) as c, TestClient(app) as adm:
        assert c.get('/').status_code==200
        assert c.get('/api/health').json()['status']=='ok'
        assert c.get('/api/health').json()['database']=='sqlite'
        assert c.get('/static/site.js').status_code==200
        rows=c.get('/api/activities').json();assert len(rows)==7;assert rows[2]['phone']=='21996259159'
        assert c.get('/api/admin/queue').status_code==401
        assert c.post('/api/comments',json={'body':'Olá'}).status_code==401
        assert c.post('/api/register',json={'name':'Morador','email':'teste@example.com','password':'senha-teste-123'}).status_code==200
        assert c.get('/api/me').json()['admin']==False
        assert c.get('/api/admin/queue').status_code==403
        assert c.post('/api/register',json={'name':'Morador','email':'teste@example.com','password':'senha-teste-123'}).status_code==409
        comment=c.post('/api/comments',json={'body':'Ótima atividade!'}).json()['id'];assert c.get('/api/comments').json()==[]
        post=c.post('/api/posts',json={'title':'Evento comunitário','category':'Eventos','body':'Encontro de moradores'}).json()['id'];assert c.get('/api/posts').json()==[]
        interest=c.post('/api/activities/1/interest',json={'consent':True}).json()['id'];assert c.post('/api/activities/1/interest',json={'consent':True}).status_code==409
        s={'nome':'Teste','contato':'teste@example.com','atividade':'Yoga','categoria':'Bem-estar','publico':'Adultos','local':'Praça','dias':'Quarta','inicio':'10:00','fim':'11:00','custo':'Gratuita','autorizacao':True}
        assert c.post('/api/suggestions',json=s).status_code==200
        with Session(engine) as db:db.add(User(name='Admin',email='admin@example.com',password=ph.hash('admin-teste-123'),admin=True));db.commit()
        assert adm.post('/api/login',json={'email':'admin@example.com','password':'admin-teste-123'}).status_code==200
        assert len(adm.get('/api/admin/queue').json())==4
        for eid in [comment,post,interest]:assert adm.patch(f'/api/admin/queue/{eid}',json={'status':'approved'}).status_code==200
        assert c.get('/api/comments').json()[0]['body']=='Ótima atividade!';assert c.get('/api/posts').json()[0]['title']=='Evento comunitário'
        assert c.get('/api/my-interests').json()[0]['status']=='approved'
        a=rows[0];a['capacity']=1;assert adm.put('/api/admin/activities/1',json=a).status_code==200;assert c.get('/api/activities').json()[0]['available']==0
        assert 'interesses_aprovados' in adm.get('/api/admin/analytics.csv').text
        assert c.get('/api/admin/analytics.csv').status_code==403
        assert c.post('/api/logout',json={}).status_code==200;assert c.get('/api/me').json() is None

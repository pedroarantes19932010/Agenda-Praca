import argparse,getpass
from sqlalchemy import select
from sqlalchemy.orm import Session
from main import init,engine,User,ph,SUPA
p=argparse.ArgumentParser();p.add_argument('email', nargs='?');p.add_argument('--name',default='Administrador');a=p.parse_args();init()
with Session(engine) as db:
    email=(a.email or input('E-mail do administrador: ')).strip().lower();
    from re import fullmatch
    if not fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):raise SystemExit('E-mail invalido.')
    u=db.scalar(select(User).where(User.email==email))
    if not u:
        if SUPA:raise SystemExit('Crie e confirme a conta Supabase e entre no site primeiro; depois execute novamente.')
        pwd=getpass.getpass('Senha de administrador (mín. 10 caracteres): ')
        if len(pwd)<10:raise SystemExit('Senha muito curta.')
        u=User(email=email,name=a.name,password=ph.hash(pwd),admin=True);db.add(u)
    else:u.admin=True
    db.commit();print('Administrador habilitado:',email)

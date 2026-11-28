"""Offline account recovery for an authorized operator, not a public API."""
import argparse
import getpass
import os

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from main import User, SessionToken, SUPA, engine, ph


def reset_password(db, email, password, external_auth=False):
    if external_auth:
        raise ValueError("Use a recuperação do provedor de autenticação externo.")
    if not 16 <= len(password) <= 128:
        raise ValueError("Use uma senha com 16 a 128 caracteres.")
    user = db.scalar(select(User).where(User.email == email.strip().lower()).with_for_update())
    if not user:
        raise ValueError("Conta não encontrada.")
    if user.password == "external":
        raise ValueError("Conta externa: use a recuperação do provedor.")
    user.password = ph.hash(password)
    db.execute(delete(SessionToken).where(SessionToken.user_id == user.id))
    db.commit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-maintenance", action="store_true",
                        help="Confirma que todos os servidores da aplicação estão parados.")
    args = parser.parse_args()
    if not args.confirm_maintenance:
        parser.error("Pare todos os servidores da aplicação antes de continuar.")
    if not os.getenv("DATABASE_URL"):
        parser.error("Defina DATABASE_URL explicitamente para evitar alterar o banco errado.")
    print("Banco:", engine.url.render_as_string(hide_password=True).split("?")[0])
    email = input("E-mail da conta verificada: ").strip()
    password = getpass.getpass("Nova senha (16 a 128 caracteres): ")
    if password != getpass.getpass("Confirme a senha: "):
        raise SystemExit("Senhas diferentes.")
    try:
        with Session(engine) as db:
            reset_password(db, email, password, SUPA)
    except ValueError as exc:
        raise SystemExit(str(exc))
    print("Senha redefinida; sessões anteriores revogadas.")


if __name__ == "__main__":
    main()

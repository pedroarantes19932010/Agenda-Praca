"""Manual encrypted-transport backup of the application's PostgreSQL tables.

Requires pg_dump and pg_restore on PATH. Password is requested by pg_dump.
The resulting dump is not encrypted at rest; store it on an encrypted volume.
"""
import argparse
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

TABLES = ("users", "sessions", "activities", "entries")


def backup(host, user, certificate, directory, port=5432):
    cert = Path(certificate).expanduser().resolve(strict=True)
    if not cert.is_file():
        raise ValueError("Certificado inválido")
    pg_dump = shutil.which("pg_dump")
    pg_restore = shutil.which("pg_restore")
    if not pg_dump or not pg_restore:
        raise RuntimeError("Instale os utilitários PostgreSQL pg_dump e pg_restore compatíveis com o servidor.")
    folder = Path(directory).expanduser().resolve()
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PG")}
    env.update(PGSSLMODE="verify-full", PGSSLROOTCERT=str(cert), PGCONNECT_TIMEOUT="15")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    final = folder / ("agenda-postgres-" + stamp + ".dump")
    fd, temporary = tempfile.mkstemp(prefix=".agenda-", suffix=".partial", dir=folder)
    os.close(fd)
    try:
        cmd = [
            pg_dump, "--host", host, "--port", str(port), "--username", user,
            "--dbname", "postgres", "--password", "--format=custom",
            "--no-owner", "--no-acl", "--file", temporary,
        ]
        for table in TABLES:
            cmd.extend(("--table", "public." + table))
        subprocess.run(cmd, env=env, check=True)
        if Path(temporary).stat().st_size == 0:
            raise RuntimeError("Backup vazio")
        subprocess.run([pg_restore, "--list", temporary], check=True, stdout=subprocess.DEVNULL)
        os.replace(temporary, final)
        return final
    finally:
        Path(temporary).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True)
    parser.add_argument("--user", required=True)
    parser.add_argument("--certificate", required=True)
    parser.add_argument("--directory", default="backups")
    parser.add_argument("--port", type=int, default=5432)
    args = parser.parse_args()
    print("Use a conta administrativa do banco exclusivamente para o backup.")
    print("Backup contém dados pessoais. Guarde em armazenamento criptografado.")
    print("Backup criado:", backup(args.host, args.user, args.certificate, args.directory, args.port))


if __name__ == "__main__":
    main()

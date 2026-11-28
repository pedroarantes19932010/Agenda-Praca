"""Create a consistent SQLite backup, without stopping the local server."""
from pathlib import Path
from datetime import datetime
import sqlite3

root = Path(__file__).resolve().parent
source = root / 'agenda.db'
if not source.is_file():
    raise SystemExit('Banco local ainda nao criado. Inicie o site primeiro.')
folder = root / 'backups'
folder.mkdir(exist_ok=True)
target = folder / ('agenda-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.db')
with sqlite3.connect(source.as_uri() + '?mode=ro', uri=True) as src, sqlite3.connect(target) as dst:
    src.backup(dst)
    assert dst.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
print('Backup criado:', target)

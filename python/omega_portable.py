"""Portable launcher for the local scientific Studio; no automatic updates."""
import argparse
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from contextlib import closing

REQUIRED = ('python/omega_control.py', 'studio/index.html',
            'studio/workbench.html', 'studio/earth.b64')


def prepare(root, db, port=0, create_db=False):
    if type(port) is not int or not 0 <= port <= 65535 or type(create_db) is not bool:
        raise ValueError('invalid launch options')
    root = Path(root).resolve(strict=True)
    for name in REQUIRED:
        if not (root / name).is_file():
            raise ValueError('missing Studio file: ' + name)
    path = Path(db).expanduser().resolve()
    if not path.parent.is_dir():
        raise ValueError('database parent directory does not exist')
    if path.exists():
        if not path.is_file():
            raise ValueError('database path is not a file')
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
            columns = conn.execute('PRAGMA table_info(omega_reports)').fetchall()
            if [col[1] for col in columns] != ['seq', 'kind', 'payload', 'digest']:
                raise ValueError('not a recognized Studio database')
        state = 'existing'
    elif create_db:
        state = 'new_explicitly_allowed'
    else:
        raise ValueError('database absent; specify --create-db for a new database')
    return {'database': str(path), 'database_state': state,
            'root': str(root), 'port': port, 'server_started': False,
            'command': [sys.executable, str(root / REQUIRED[0]), '--db', str(path), '--port', str(port)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True, help='Existing database or explicit new database path')
    parser.add_argument('--create-db', action='store_true', help='Allow creation if the database is absent')
    parser.add_argument('--port', type=int, default=0)
    parser.add_argument('--check', action='store_true', help='Show launch configuration without starting the server')
    args = parser.parse_args()
    try:
        config = prepare(Path(__file__).resolve().parents[1], args.db, args.port, args.create_db)
        if args.check:
            print(json.dumps(config, indent=2, ensure_ascii=True))
            return 0
        print('Scientific Studio database: ' + config['database'], flush=True)
        return subprocess.run(config['command'], cwd=config['root'], check=False).returncode
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f'OMEGA: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())

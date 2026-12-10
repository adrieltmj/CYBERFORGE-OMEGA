"""Local portable readiness checks; no installation or external network access."""
import argparse
import json
import os
import platform
import socket
import sqlite3
import sys
import tempfile
from pathlib import Path
from contextlib import closing


def _sqlite():
    with tempfile.TemporaryDirectory(prefix='omega-check-') as directory:
        db = sqlite3.connect(str(Path(directory) / 'probe.db'))
        try:
            db.execute('CREATE TABLE probe (value INTEGER)')
            db.execute('INSERT INTO probe VALUES (42)')
            db.commit()
            if db.execute('SELECT value FROM probe').fetchone() != (42,):
                raise ValueError('SQLite roundtrip mismatch')
        finally:
            db.close()


def _sqlite_uri():
    """Verify paths containing spaces, non-ASCII and URI-reserved characters."""
    with tempfile.TemporaryDirectory(prefix='omega-check-') as directory:
        path = Path(directory) / 'mesures échantillon #%.db'
        with closing(sqlite3.connect(str(path))) as db, db:
            db.execute('CREATE TABLE probe (value INTEGER)')
            db.execute('INSERT INTO probe VALUES (42)')
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
            if db.execute('SELECT value FROM probe').fetchone() != (42,):
                raise ValueError('SQLite URI roundtrip mismatch')
            try:
                db.execute('INSERT INTO probe VALUES (43)')
            except sqlite3.OperationalError as exc:
                if getattr(exc, 'sqlite_errorcode', 0) & 255 != sqlite3.SQLITE_READONLY:
                    raise
            else:
                raise ValueError('SQLite read-only mode not enforced')
        with closing(sqlite3.connect(str(path))) as db:
            if db.execute('SELECT value FROM probe').fetchall() != [(42,)]:
                raise ValueError('SQLite probe data changed')


def _loopback():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen(1)
        if listener.getsockname()[1] <= 0:
            raise ValueError('invalid assigned port')


def _probe(name, fn):
    try:
        fn()
        return {'name': name, 'status': 'verified'}
    except (OSError, ValueError, RuntimeError, sqlite3.Error, ImportError) as exc:
        return {'name': name, 'status': 'failed', 'error': type(exc).__name__}


def readiness():
    root = Path(__file__).resolve().parents[1]
    executable = root / 'target' / 'release' / ('cyberforge-omega.exe' if os.name == 'nt' else 'cyberforge-omega')
    checks = [_probe('sqlite_file_roundtrip', _sqlite), _probe('loopback_ephemeral_port', _loopback),
              _probe('sqlite_unicode_readonly_uri', _sqlite_uri)]
    return {'schema': 1, 'system': platform.system(), 'machine': platform.machine(),
            'python': platform.python_version(), 'android_api': getattr(sys, 'getandroidapilevel', lambda: None)(),
            'checks': checks, 'core_probes_passed': all(x['status'] == 'verified' for x in checks),
            'rust_cli_present': executable.is_file(), 'rust_cli_execution_verified': False,
            'full_application_verified': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--strict', action='store_true', help='Return nonzero if a core probe fails')
    args = parser.parse_args()
    report = readiness()
    print(json.dumps(report, indent=2, allow_nan=False))
    raise SystemExit(1 if args.strict and not report['core_probes_passed'] else 0)

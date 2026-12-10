import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from omega_portable import prepare, REQUIRED


class PortableTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'source tree'
        for name in REQUIRED:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.db = Path(tmp.name) / 'existing data.sqlite3'

    def make_db(self):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('CREATE TABLE omega_reports (seq INTEGER PRIMARY KEY, kind TEXT, payload TEXT, digest TEXT)')
            db.execute("INSERT INTO omega_reports VALUES (1,'plan','example','digest')")

    def test_explicit_new_database(self):
        with self.assertRaises(ValueError):
            prepare(self.root, self.db)
        r = prepare(self.root, self.db, create_db=True)
        self.assertEqual(r['database_state'], 'new_explicitly_allowed')
        self.assertFalse(self.db.exists())
        self.assertFalse(r['server_started'])

    def test_existing_database_preserved(self):
        self.make_db()
        before = self.db.read_bytes()
        r = prepare(self.root, self.db, 19080)
        self.assertEqual(r['database_state'], 'existing')
        self.assertEqual(r['command'][-4:], ['--db', str(self.db.resolve()), '--port', '19080'])
        self.assertEqual(self.db.read_bytes(), before)

    def test_foreign_database(self):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('CREATE TABLE unrelated (x INTEGER)')
        with self.assertRaises(ValueError):
            prepare(self.root, self.db, create_db=True)

    def test_missing_distribution_file(self):
        (self.root / REQUIRED[-1]).unlink()
        with self.assertRaises(ValueError):
            prepare(self.root, self.db, create_db=True)

    def test_invalid_options(self):
        for port in (-1, 65536, True, '0'):
            with self.assertRaises(ValueError):
                prepare(self.root, self.db, port, True)
        with self.assertRaises(ValueError):
            prepare(self.root, self.db, create_db=1)

    def test_missing_parent_and_directory(self):
        for path in (self.db.parent / 'absent' / 'db', self.db.parent):
            with self.assertRaises(ValueError):
                prepare(self.root, path, create_db=True)

    def test_non_sqlite_file(self):
        self.db.write_text('not sqlite')
        with self.assertRaises(sqlite3.Error):
            prepare(self.root, self.db, create_db=True)
        self.assertEqual(self.db.read_text(), 'not sqlite')

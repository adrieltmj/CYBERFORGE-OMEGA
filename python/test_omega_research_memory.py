import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from omega_research_memory import ResearchMemory


class ResearchMemoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'research.db'
        self.store = ResearchMemory(self.path)

    def test_reopen_and_revision(self):
        a = self.store.save('a',[1,2],[2,3])
        b = self.store.save('a',[1,2],[0,1])
        self.assertEqual((a['revision'],b['revision']),(1,2))
        self.assertEqual(ResearchMemory(self.path).history('a'),[a,b])
        self.assertNotEqual(a['sha256'],b['sha256'])

    def test_idempotent_latest(self):
        a = self.store.save('a',[1,2],[2,3])
        self.assertEqual(a,self.store.save('a',[1.,2.],[2.,3.]))
        self.assertEqual(len(self.store.history('a')),1)

    def test_isolation(self):
        self.store.save('a',[1,2],[2,3])
        self.assertEqual(self.store.history('b'),[])
        self.assertEqual(self.store.save('b',[1,2],[2,3])['revision'],1)

    def test_capacity_no_eviction(self):
        with patch('omega_research_memory.MAX_REVISIONS',2):
            a = self.store.save('a',[1,2],[2,3])
            b = self.store.save('a',[1,2],[3,4])
            with self.assertRaises(ValueError): self.store.save('b',[1,2],[2,3])
            self.assertEqual(self.store.history('a'),[a,b])
            self.assertEqual(self.store.save('a',[1,2],[3,4]),b)

    def test_corruption(self):
        self.store.save('a',[1,2],[2,3])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE research_revisions SET payload='{}'")
        with self.assertRaises(ValueError): self.store.history('a')
        with self.assertRaises(ValueError): self.store.save('a',[1,2],[0,1])

    def test_missing_revision(self):
        self.store.save('a',[1,2],[2,3])
        self.store.save('a',[1,2],[0,1])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('DELETE FROM research_revisions WHERE revision=1')
        with self.assertRaises(ValueError): self.store.history('a')

    def test_invalid_inputs(self):
        for name in ('', 'bad name', 'a'*65):
            with self.assertRaises(ValueError): self.store.save(name,[1,2],[2,3])
        with self.assertRaises(ValueError): self.store.save('a',[1],[2])
        self.assertEqual(self.store.history('a'),[])

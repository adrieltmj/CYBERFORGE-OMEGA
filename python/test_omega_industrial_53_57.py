import sqlite3
import unittest
from omega_compute_cache import ComputeCache

class CacheTrimTests(unittest.TestCase):
    def test_retains_newest_contiguous_prefix(self):
        db=sqlite3.connect(':memory:');self.addCleanup(db.close)
        db.execute('CREATE TABLE omega_compute_cache(seq INTEGER PRIMARY KEY,bytes INTEGER)')
        db.executemany('INSERT INTO omega_compute_cache VALUES (?,?)',[(i,32768) for i in range(1,10)])
        cache=ComputeCache.__new__(ComputeCache)
        cache._trim(db,'eco')
        self.assertEqual(db.execute('SELECT seq FROM omega_compute_cache ORDER BY seq').fetchall(),[(6,),(7,),(8,),(9,)])
    def test_reject_invalid_size(self):
        db=sqlite3.connect(':memory:');self.addCleanup(db.close)
        db.execute('CREATE TABLE omega_compute_cache(seq INTEGER PRIMARY KEY,bytes INTEGER)')
        db.execute('INSERT INTO omega_compute_cache VALUES (1,-1)')
        with self.assertRaises(ValueError): ComputeCache.__new__(ComputeCache)._trim(db,'eco')

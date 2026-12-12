import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock,patch
from omega_titan_memory import DiskStatistics
from omega_titan_memory_cli import main

def tuner(profile='eco'):
    t=Mock();t.snapshot.return_value=dict(profile=profile,limits=dict(workers=1),hardware=dict(available_bytes=4*1024**3))
    return t

class MemoryTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.source=self.root/'data.txt';self.db=self.root/'stats.db'
        self.source.write_bytes(b'1.5\n-2\n1.5\n3\n'*100)
        self.m=DiskStatistics.create(self.db,self.source,True);self.t=tuner()
    def step(self,chunks=1):
        return self.m.run(self.t,self.m.status()['sha256'],chunks,10,True)
    def complete(self):
        return self.step(64)['report']
    def test_resume_exact_statistics(self):
        first=self.step()['report'];self.assertEqual(first['count'],256)
        self.m=DiskStatistics(self.db)
        self.assertTrue(self.complete()['complete'])
        r=self.m.result(self.t,10,True)
        self.assertEqual(r['count'],400);self.assertEqual(r['mean'],'1')
        self.assertEqual(r['median'],'3/2');self.assertEqual(r['variance'],'27/8')
        self.assertEqual(r['minimum'],'-2');self.assertEqual(r['maximum'],'3')
        self.assertEqual(r['distinct'],3);self.assertTrue(r['frequency_totals_verified'])
    def test_chunk_independent_chain(self):
        self.complete();a=self.m.status()
        other=DiskStatistics.create(self.root/'other.db',self.source,True)
        other.run(tuner('workstation'),other.status()['sha256'],1,10,True)
        self.assertEqual(a['line_chain_sha256'],other.status()['line_chain_sha256'])
    def test_pressure_and_time_no_commit(self):
        initial=self.m.status()
        self.t.snapshot.side_effect=[tuner().snapshot(),dict(limits=dict(workers=1),energy=dict(pause_long_work=True))]
        self.assertEqual(self.step()['reason'],'resource_pressure')
        self.assertEqual(self.m.status(),initial)
        clock=Mock(side_effect=[0,0,2])
        out=self.m.run(tuner(),initial['sha256'],1,1,True,clock=clock)
        self.assertEqual(out['reason'],'time_budget');self.assertEqual(self.m.status(),initial)
    def test_modified_source_refused(self):
        self.step();self.source.write_bytes(b'0\n')
        with self.assertRaises(ValueError):self.complete()
    def test_bad_input_transaction(self):
        source=self.root/'bad.txt';source.write_bytes(b'1\ninvalid\n')
        m=DiskStatistics.create(self.root/'bad.db',source,True)
        with self.assertRaises(ValueError):m.run(self.t,m.status()['sha256'],1,10,True)
        self.assertEqual(m.status()['count'],0)
    def test_frequency_corruption(self):
        self.complete()
        with closing(sqlite3.connect(self.db)) as db, db:db.execute('UPDATE frequencies SET count=count+1')
        with self.assertRaises(ValueError):self.m.result(self.t,10,True)
    def test_stale_and_incomplete(self):
        old=self.m.status()['sha256'];self.step()
        with self.assertRaises(ValueError):self.m.run(self.t,old,1,10,True)
        with self.assertRaises(ValueError):self.m.result(self.t,10,True)
        with self.assertRaises(ValueError):self.m.run(self.t,self.m.status()['sha256'],1,10,False)
    def test_even_median_and_cli(self):
        source=self.root/'even.txt';source.write_bytes(b'1\n4\n')
        db=self.root/'even.db'
        self.assertEqual(main(['create',str(db),str(source),'--confirm']),0)
        m=DiskStatistics(db)
        with patch('omega_titan_memory_cli.AutoTuner',return_value=self.t):
            self.assertEqual(main(['run',str(db),'--expected-sha256',m.status()['sha256'],'--confirm']),0)
            self.assertEqual(main(['result',str(db),'--confirm']),0)
        self.assertEqual(m.result(self.t,10,True)['median'],'5/2')

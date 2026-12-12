import tempfile
import unittest
from contextlib import closing
import sqlite3
from pathlib import Path
from unittest.mock import Mock
from omega_titan_scalable import preview,ScalableStore,chunk_size,audit_scalable
from omega_cpu_policy import AdmissionPaused

def spec(n=1000):
    return dict(coefficients=[0,0,1],lower=0,upper=1,steps=n)
def state(profile='eco',free=4*1024**3):
    return dict(profile=profile,hardware=dict(available_bytes=free),limits=dict(workers=1))
class DB:
    def __init__(self,path):self.path=path
    def connect(self):return sqlite3.connect(self.path)

class ScalableTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.db=DB(Path(self.temp.name)/'test.db')
        self.store=ScalableStore(self.db);self.tuner=Mock();self.tuner.snapshot.return_value=state()
    def start(self,n=1000):
        q=spec(n);p=preview(q);return self.store.start(q,p['spec_sha256'],True)
    def runjob(self,r,**kw):
        return self.store.run(self.tuner,r['id'],r['sha256'],kw.get('chunks',1),kw.get('seconds',10),True)
    def test_resume_and_reference(self):
        r=self.start();first=self.runjob(r)['report']
        self.assertEqual(first['completed'],256);self.assertIsNone(first['estimate'])
        self.store=ScalableStore(self.db)
        out=self.runjob(first,chunks=8)['report']
        self.assertTrue(out['complete']);self.assertAlmostEqual(out['estimate'],1/3-1/(12*1000**2),places=14)
        self.assertAlmostEqual(out['analytic_reference'],1/3)
    def test_chunk_boundaries_do_not_change_result(self):
        a=self.start();b=self.start()
        x=self.runjob(a,chunks=8)['report']
        self.tuner.snapshot.return_value=state('workstation')
        y=self.runjob(b)['report']
        self.assertEqual(x['estimate'],y['estimate'])
    def test_resource_pause_no_commit(self):
        r=self.start();self.tuner.snapshot.side_effect=[state(),dict(state(),energy={'pause_long_work':True})]
        out=self.runjob(r)
        self.assertEqual(out['reason'],'resource_pressure');self.assertEqual(out['report']['sha256'],r['sha256'])
    def test_time_budget_no_commit(self):
        r=self.start();clock=Mock(side_effect=[0,0,2])
        out=self.store.run(self.tuner,r['id'],r['sha256'],1,1,True,clock=clock)
        self.assertEqual(out['reason'],'time_budget');self.assertEqual(out['samples_committed'],0)
    def test_stale_and_confirmation(self):
        r=self.start();self.runjob(r)
        with self.assertRaises(ValueError):self.runjob(r)
        with self.assertRaises(ValueError):self.store.run(self.tuner,r['id'],r['sha256'],1,1,False)
    def test_adaptive_limits(self):
        self.assertEqual(chunk_size(state('workstation')),8192)
        self.assertEqual(chunk_size(state('workstation',None)),128)
        self.assertEqual(chunk_size(state('workstation',800*1024**2)),256)
        with self.assertRaises(AdmissionPaused):chunk_size(state('eco',1))
    def test_corruption_audit_and_removal(self):
        r=self.start();self.assertEqual(len(self.store.history()['records']),1)
        self.store.remove(r['id'],r['sha256'],True);self.assertEqual(self.store.history()['records'],[])
        r=self.start()
        with closing(self.db.connect()) as db, db:db.execute("UPDATE omega_titan_scalable SET payload='{}'")
        with closing(self.db.connect()) as db, db:
            with self.assertRaises(ValueError):audit_scalable(db)
    def test_input_and_capacity(self):
        for q in [spec(True),spec(10_000_001),dict(spec(),lower=2),dict(spec(),coefficients=[float('nan')])]:
            with self.assertRaises(ValueError):preview(q)
        for _ in range(8):self.start()
        with self.assertRaises(ValueError):self.start()

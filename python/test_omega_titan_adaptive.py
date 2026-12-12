import tempfile
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock,patch
from omega_titan_adaptive import AdaptiveMatrix,audit_adaptive
from omega_cpu_policy import AdmissionPaused
from omega_genesis import _hash

class DB:
    def __init__(self,path):self.path=path
    def connect(self):return sqlite3.connect(self.path)

def state():
    return dict(profile='workstation',limits=dict(workers=4),
                hardware=dict(effective_cpus=8,total_bytes=16*1024**3,available_bytes=8*1024**3))

class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.db=DB(Path(t.name)/'x.db');self.m=AdaptiveMatrix(self.db)
        self.t=Mock();self.t.snapshot.return_value=state()
        self.spec=dict(left=[[1,2]]*16,right=[[1],[2]],max_workers=4)
        p=patch('omega_titan_parallel.cpu_capacity',return_value=dict(effective_cpus=8))
        p.start();self.addCleanup(p.stop)
    def fake(self,tuner,spec,digest,confirm):
        values=[[5.]]*16
        return dict(values=values,result_sha256=_hash(values),full_reference_match=True,
                    median_seconds={1:1.,2:.5,4:.95}[spec['workers']])
    def prepare(self):return self.m.prepare(self.spec,self.t.snapshot())
    def bench(self,executor=None):
        return self.m.benchmark(self.t,self.spec,self.prepare()['approval_sha256'],True,executor=executor or self.fake)
    def test_persistent_recommendation(self):
        self.assertFalse(self.prepare()['measured_history'])
        r=self.bench();self.assertEqual(r['recommendation']['workers'],2)
        self.m=AdaptiveMatrix(self.db);self.assertEqual(self.prepare()['recommendation']['workers'],2)
        self.assertEqual(len(r['record']['trials']),4)
        self.assertTrue(all(len(t['seconds'])==3 for t in r['record']['trials']))
    def test_conservative_margin(self):
        def slow(*args):
            r=self.fake(*args);r['median_seconds']=1. if args[1]['workers']==1 else .9
            return r
        self.assertEqual(self.bench(slow)['recommendation']['workers'],1)
    def test_context_change(self):
        self.bench();self.t.snapshot.return_value=dict(state(),profile='eco',limits={'workers':1})
        self.assertIsNone(self.prepare()['recommendation'])
    def test_result_mismatch_no_record(self):
        def wrong(*args):
            r=self.fake(*args)
            if args[1]['workers']>1:r.update(values=[[9.]],result_sha256=_hash([[9.]]))
            return r
        with self.assertRaises(ValueError):self.bench(wrong)
        self.assertFalse(self.prepare()['measured_history'])
    def test_pressure_no_record(self):
        def pause(*args):raise AdmissionPaused('paused')
        with self.assertRaises(AdmissionPaused):self.bench(pause)
        self.assertFalse(self.prepare()['measured_history'])
    def test_consent_and_stale(self):
        p=self.prepare()
        with self.assertRaises(ValueError):self.m.benchmark(self.t,self.spec,p['approval_sha256'],False)
        with self.assertRaises(ValueError):self.m.benchmark(self.t,self.spec,'0'*64,True)
        with self.assertRaises(ValueError):self.m.run(self.t,self.spec,p['approval_sha256'],True)
    def test_real_serial_benchmark_and_run(self):
        self.spec['max_workers']=1
        p=self.prepare();r=self.m.benchmark(self.t,self.spec,p['approval_sha256'],True)
        out=self.m.run(self.t,self.spec,p['approval_sha256'],True)
        self.assertEqual(out['report']['values'],[[5.]]*16)
        self.assertTrue(r['persisted'])
    def test_audit_and_clear(self):
        self.bench()
        with closing(self.db.connect()) as db, db:self.assertEqual(audit_adaptive(db),1)
        with closing(self.db.connect()) as db, db:db.execute("UPDATE omega_titan_adaptive SET payload='{}'")
        with closing(self.db.connect()) as db, db:
            with self.assertRaises(ValueError):audit_adaptive(db)
        self.assertEqual(self.m.clear(True)['removed'],1)
        self.assertFalse(self.prepare()['measured_history'])

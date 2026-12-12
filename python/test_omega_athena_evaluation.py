import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import Mock
from omega_control import ReportStore
from omega_athena_evaluation import SelfEvaluation,audit_evaluations,preview
from omega_workbench import run_plan
from omega_genesis import _hash
from omega_cpu_policy import AdmissionPaused

class EvaluationTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.store=ReportStore(Path(t.name)/'db');self.e=SelfEvaluation(self.store)
        self.t=Mock();self.t.snapshot.return_value=dict(limits=dict(workers=1))
    def execute(self,seed=42,rounds=1,**kwargs):
        p=preview(seed,rounds)
        return self.e.run(self.t,seed,rounds,p['approval_sha256'],True,**kwargs)
    def test_real_suite(self):
        r=self.execute(rounds=2);self.assertEqual(r['score']['passed'],16)
        self.assertEqual(r['score']['per_skill']['invalid_input_rejection'],dict(passed=4,total=4))
        self.assertFalse(r['general_intelligence_measured'])
    def test_reproducibility_and_restart(self):
        a=self.execute();b=self.execute()
        self.assertNotEqual(a['id'],b['id']);self.assertEqual(a['suite_sha256'],b['suite_sha256'])
        self.e=SelfEvaluation(self.store)
        self.assertEqual(self.e.compare(self.t,a['id'],b['id'])['changes'],[])
    def test_detect_regression(self):
        a=self.execute()
        def wrong(plan,**kw):
            r=run_plan(plan,**kw);r['report']['results'][1]['result']['dot']=999
            r['sha256']=_hash(r['report']);return r
        b=self.execute(executor=wrong)
        self.assertEqual(b['score']['passed'],7)
        self.assertEqual(self.e.compare(self.t,a['id'],b['id'])['regressions'],1)
        self.assertEqual(self.e.compare(self.t,b['id'],a['id'])['improvements'],1)
    def test_different_suite_refused(self):
        a=self.execute();b=self.execute(seed=43)
        with self.assertRaises(ValueError):self.e.compare(self.t,a['id'],b['id'])
    def test_consent_and_digest(self):
        p=preview(42,1)
        with self.assertRaises(ValueError):self.e.run(self.t,42,1,p['approval_sha256'],False)
        with self.assertRaises(ValueError):self.e.run(self.t,42,1,'0'*64,True)
        self.assertEqual(self.e.history(self.t)['records'],[])
    def test_corruption(self):
        self.execute()
        with closing(self.store.connect()) as db,db:
            self.assertEqual(audit_evaluations(db),1)
            db.execute("UPDATE athena_evaluations SET payload='{}'")
        with self.assertRaises(ValueError):self.e.history(self.t)
    def test_pressure(self):
        self.t.snapshot.return_value=dict(limits=dict(workers=1),energy=dict(pause_long_work=True))
        with self.assertRaises(AdmissionPaused):self.execute()
    def test_invalid_budget(self):
        for seed,rounds in [(True,1),(0,0),(0,3),(-1,1)]:
            with self.assertRaises(ValueError):preview(seed,rounds)

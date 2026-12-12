import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import Mock
from omega_control import ReportStore
from omega_workbench import run_plan
from omega_genesis import _hash
from omega_athena_errors import ErrorLessons,audit_errors
from omega_cpu_policy import AdmissionPaused

def plan(left=None):
    return [dict(id='a',operation='dot',parameters=dict(left=[1,2] if left is None else left,right=[3,4]))]

class ErrorTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.store=ReportStore(Path(t.name)/'db');self.e=ErrorLessons(self.store)
        self.t=Mock();self.t.snapshot.return_value=dict(limits=dict(workers=1))
    def save(self,r):
        self.store.save('plan',r);return r['sha256']
    def refs(self,same=True):
        bad=run_plan(plan() if same else plan([]))
        if same:
            bad['report']['results'][0]['result']['dot']=999
            bad['sha256']=_hash(bad['report'])
        return dict(failure_sha256=self.save(bad),failure_id='a',
                    correction_sha256=self.save(run_plan(plan())),correction_id='a')
    def add(self,refs):
        p=self.e.preview(self.t,refs)
        return self.e.register(self.t,refs,p['candidate_sha256'],True)
    def test_verified_same_input_and_preflight(self):
        r=self.add(self.refs());self.assertEqual(r['lesson']['lesson_type'],'same_input_verified_result')
        self.e=ErrorLessons(self.store)
        w=self.e.preflight(self.t,plan())
        self.assertEqual(w['known_error_matches'],1);self.assertFalse(w['plan_modified'])
        self.assertEqual(self.e.preflight(self.t,plan([2,2]))['known_error_matches'],0)
    def test_different_input_not_proven_fix(self):
        r=self.add(self.refs(False))['lesson']
        self.assertEqual(r['lesson_type'],'different_input_verified_example')
        self.assertFalse(r['cause_proven'])
        self.assertEqual(self.e.preflight(self.t,plan([]))['known_error_matches'],1)
    def test_invalid_correction(self):
        refs=self.refs();refs['correction_sha256']=refs['failure_sha256']
        with self.assertRaises(ValueError):self.e.preview(self.t,refs)
    def test_success_is_not_failure(self):
        refs=self.refs();refs['failure_sha256']=refs['correction_sha256']
        with self.assertRaises(ValueError):self.e.preview(self.t,refs)
    def test_consent_and_binding(self):
        refs=self.refs();p=self.e.preview(self.t,refs)
        with self.assertRaises(ValueError):self.e.register(self.t,refs,p['candidate_sha256'],False)
        with self.assertRaises(ValueError):self.e.register(self.t,refs,'0'*64,True)
        self.assertEqual(self.e.history(self.t)['lessons'],[])
    def test_duplicate_and_read(self):
        refs=self.refs();a=self.add(refs);b=self.add(refs)
        self.assertTrue(b['duplicate'])
        self.assertEqual(self.e.read(self.t,a['lesson']['id'])['lesson']['id'],a['lesson']['id'])
    def test_corruption(self):
        self.add(self.refs())
        with closing(self.store.connect()) as db,db:
            self.assertEqual(audit_errors(db),1)
            db.execute("UPDATE athena_error_lessons SET payload='{}'")
        with self.assertRaises(ValueError):self.e.preflight(self.t,plan())
    def test_pressure(self):
        self.t.snapshot.return_value=dict(limits=dict(workers=1),energy=dict(pause_long_work=True))
        with self.assertRaises(AdmissionPaused):self.e.preflight(self.t,plan())

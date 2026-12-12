import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import Mock
from omega_control import ReportStore
from omega_athena_learning import LearningStore,audit_learning
from omega_workbench import run_plan,canonical
from omega_genesis import _hash
from omega_cpu_policy import AdmissionPaused

PARAMS=dict(left=[1,2],right=[3,4])
def plan(key='a'):
    return [dict(id=key,operation='dot',parameters=PARAMS)]
class LearningTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.store=ReportStore(Path(t.name)/'db');self.l=LearningStore(self.store)
        self.t=Mock();self.t.snapshot.return_value=dict(limits=dict(workers=1))
    def candidate(self,key='a'):
        r=run_plan(plan(key));self.store.save('plan',r)
        p=self.l.preview(self.t,r['sha256'],key)
        return self.l.register(self.t,r['sha256'],key,p['candidate_sha256'],True)
    def recall(self,params=PARAMS):return self.l.recall(self.t,'dot',params)
    def activate(self,v,expected=None):return self.l.activate(self.t,v['topic'],v['id'],expected,True)
    def test_candidate_not_active_and_exact_recall(self):
        v=self.candidate();self.assertFalse(self.recall()['found'])
        self.activate(v)
        self.l=LearningStore(self.store)
        r=self.recall();self.assertEqual(r['knowledge']['answer'],{'dot':11.})
        self.assertFalse(self.recall(dict(left=[2,2],right=[3,4]))['found'])
        self.assertFalse(r['model_weights_changed'])
    def test_versions_and_rollback(self):
        a=self.candidate('a');b=self.candidate('b')
        self.assertEqual(a['topic'],b['topic']);self.assertNotEqual(a['id'],b['id'])
        self.activate(a);self.activate(b,a['id']);self.activate(a,b['id'])
        self.assertEqual(self.recall()['knowledge']['id'],a['id'])
        self.l.activate(self.t,a['topic'],None,a['id'],True)
        self.assertFalse(self.recall()['found']);self.assertEqual(len(self.l.history(self.t)['revisions']),4)
    def test_stale_and_wrong_topic(self):
        a=self.candidate();self.activate(a)
        with self.assertRaises(ValueError):self.activate(a)
        with self.assertRaises(ValueError):self.l.activate(self.t,'0'*64,a['id'],None,True)
    def test_wrong_math_rejected(self):
        r=run_plan(plan());r['report']['results'][0]['result']['dot']=999
        r['sha256']=_hash(r['report']);self.store.save('plan',r)
        with self.assertRaises(ValueError):self.l.preview(self.t,r['sha256'],'a')
    def test_consent_and_candidate_binding(self):
        r=run_plan(plan());self.store.save('plan',r)
        p=self.l.preview(self.t,r['sha256'],'a')
        with self.assertRaises(ValueError):self.l.register(self.t,r['sha256'],'a',p['candidate_sha256'],False)
        with self.assertRaises(ValueError):self.l.register(self.t,r['sha256'],'a','0'*64,True)
        self.assertEqual(self.l.history(self.t)['candidates'],[])
    def test_audit_corruption(self):
        a=self.candidate();self.activate(a)
        with closing(self.store.connect()) as db,db:
            self.assertEqual(audit_learning(db),1)
            db.execute("UPDATE athena_learning_events SET payload='{}'")
        with self.assertRaises(ValueError):self.recall()
    def test_pressure(self):
        self.t.snapshot.return_value=dict(limits=dict(workers=1),energy=dict(pause_long_work=True))
        with self.assertRaises(AdmissionPaused):self.recall()
    def test_only_checked_fields(self):
        r=run_plan([dict(id='s',operation='describe',parameters=dict(values=[1,2,3]))])
        self.store.save('plan',r)
        p=self.l.preview(self.t,r['sha256'],'s')
        self.assertEqual(set(p['answer']),{'count','mean','variance'})

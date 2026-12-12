import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import Mock,patch
from omega_control import create_server
from omega_athena_evaluation import preview as eval_preview
from omega_athena_improvement import audit_improvement,active_reference
from omega_athena_skills import preview as skill_preview
from omega_workbench import run_plan
from omega_genesis import _hash

class ImprovementTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.s=create_server(0,Path(t.name)/'db');self.addCleanup(self.s.server_close)
        self.t=Mock();self.t.snapshot.return_value=dict(profile='balanced',limits=dict(workers=2,batch_credit_limit=24),hardware=dict(available_bytes=4*1024**3))
        self.s.autotune=self.t;self.i=self.s.athena_improvement
    def evaluate(self,seed=42,wrong=False,negative=False):
        p=eval_preview(seed,1)
        def executor(plan,**kw):
            r=run_plan(plan,**kw)
            if wrong:r['report']['results'][1]['result']['dot']=999
            if negative:
                v=r['report']['results'][6];v.pop('error',None);v.update(status='ok',result={'dot':0})
            r['sha256']=_hash(r['report']);return r
        return self.s.athena_evaluation.run(self.t,seed,1,p['approval_sha256'],True,executor=executor)['id']
    def prep(self,target,action='promote'):
        previous=self.i.history(self.t)['revision_sha256']
        return self.i.preview(self.t,target,action,previous)
    def apply(self,target,action='promote'):
        p=self.prep(target,action);self.assertTrue(p['admissible'])
        return self.i.register(self.t,target,action,p['event']['previous'],p['event']['sha256'],True)
    def test_improvement_and_rollback(self):
        a=self.evaluate(wrong=True);b=self.evaluate()
        self.apply(a);r=self.apply(b)
        self.assertEqual(r['event']['decision']['improvements'],['case2'])
        self.apply(a,'rollback')
        self.assertEqual(active_reference(self.s.store)['evaluation'],a)
        self.assertEqual(len(self.i.history(self.t)['events']),3)
    def test_regression_blocked(self):
        a=self.evaluate();b=self.evaluate(wrong=True);self.apply(a)
        p=self.prep(b);self.assertFalse(p['admissible']);self.assertIn('case_regression',p['reasons'])
        with self.assertRaises(ValueError):self.i.register(self.t,b,'promote',p['event']['previous'],p['event']['sha256'],True)
    def test_invalid_rejection_gate(self):
        a=self.evaluate(negative=True)
        self.assertIn('invalid_input_rejection_failed',self.prep(a)['reasons'])
    def test_wrong_suite_and_unseen_rollback(self):
        a=self.evaluate();b=self.evaluate();c=self.evaluate(seed=43);self.apply(a)
        with self.assertRaises(ValueError):self.prep(c)
        with self.assertRaises(ValueError):self.prep(b,'rollback')
    def test_stale_and_consent(self):
        a=self.evaluate();b=self.evaluate();p=self.prep(a)
        with self.assertRaises(ValueError):self.i.register(self.t,a,'promote',None,p['event']['sha256'],False)
        self.apply(b)
        with self.assertRaises(ValueError):self.i.register(self.t,a,'promote',None,p['event']['sha256'],True)
    def test_skill_integration(self):
        a=self.evaluate();b=self.evaluate()
        q=dict(plan=[dict(id='d',operation='dot',parameters=dict(left=[1,2],right=[3,4]))],evaluation=a,max_workers=1,preference='conservative')
        self.assertTrue(skill_preview(self.s,q)['admissible'])
        self.apply(b)
        self.assertIn('evaluation_not_active_reference',skill_preview(self.s,q)['reasons'])
        q['evaluation']=b;self.assertTrue(skill_preview(self.s,q)['admissible'])
    def test_corruption(self):
        self.apply(self.evaluate())
        with closing(self.s.store.connect()) as db,db:
            self.assertEqual(audit_improvement(db),1)
            db.execute("UPDATE athena_improvement_events SET payload='{}'")
        with self.assertRaises(ValueError):active_reference(self.s.store)
    def test_version_gate(self):
        a=self.evaluate()
        with patch('omega_athena_improvement.PRODUCT_VERSION','different'):
            self.assertIn('evaluation_version_changed',self.prep(a)['reasons'])

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from omega_control import create_server
from omega_athena_skills import preview,run
from omega_athena_evaluation import preview as eval_preview
from omega_workbench import run_plan
from omega_genesis import _hash

DOT=dict(id='d',operation='dot',parameters=dict(left=[1,2],right=[3,4]))
def state():
    return dict(profile='balanced',limits=dict(workers=2,batch_credit_limit=24),
                hardware=dict(available_bytes=4*1024**3),energy={})

class SkillsTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.s=create_server(0,Path(t.name)/'db');self.addCleanup(self.s.server_close)
        self.s.autotune=Mock();self.s.autotune.snapshot.return_value=state()
        self.eval=self.evaluate()
        self.spec=dict(plan=[DOT],evaluation=self.eval,max_workers=2,preference='conservative')
    def evaluate(self,**kw):
        p=eval_preview(42,1)
        return self.s.athena_evaluation.run(self.s.autotune,42,1,p['approval_sha256'],True,**kw)['id']
    def test_real_selected_execution(self):
        p=preview(self.s,self.spec);self.assertTrue(p['admissible'])
        self.assertEqual(p['route'],'serial_cpu')
        r=run(self.s,self.spec,p['approval_sha256'],True)
        self.assertTrue(r['selected_claims_checked'])
        self.assertEqual(self.s.store.history('plan')[-1]['report']['results'][0]['result']['dot'],11.)
    def test_unevaluated_skill(self):
        q=dict(self.spec,plan=[dict(id='a',operation='certified_sqrt',parameters=dict(value=4))])
        self.assertIn('skill_not_evaluated',preview(self.s,q)['reasons'])
    def test_failed_evaluation(self):
        def wrong(plan,**kw):
            r=run_plan(plan,**kw);r['report']['results'][1]['result']['dot']=999
            r['sha256']=_hash(r['report']);return r
        q=dict(self.spec,evaluation=self.evaluate(executor=wrong))
        self.assertIn('evaluation_failure',preview(self.s,q)['reasons'])
    def test_known_error_blocks_execution(self):
        p=preview(self.s,self.spec)
        a=run_plan([DOT]);b=run_plan([DOT]);b['report']['results'][0]['result']['dot']=999;b['sha256']=_hash(b['report'])
        self.s.store.save('plan',a);self.s.store.save('plan',b)
        refs=dict(failure_sha256=b['sha256'],failure_id='d',correction_sha256=a['sha256'],correction_id='d')
        e=self.s.athena_errors.preview(self.s.autotune,refs)
        self.s.athena_errors.register(self.s.autotune,refs,e['candidate_sha256'],True)
        self.assertIn('known_error_match',preview(self.s,self.spec)['reasons'])
        with self.assertRaises(ValueError):run(self.s,self.spec,p['approval_sha256'],True)
    def test_backend_not_evaluated(self):
        q=dict(self.spec,plan=[dict(id='m',operation='matrix_product',parameters=dict(left=[[1]],right=[[2]],backend='rust'))])
        self.assertIn('backend_not_evaluated',preview(self.s,q)['reasons'])
    def test_profile_and_consent(self):
        p=preview(self.s,self.spec)
        with self.assertRaises(ValueError):run(self.s,self.spec,p['approval_sha256'],False)
        self.s.autotune.snapshot.return_value=dict(state(),profile='eco')
        with self.assertRaises(ValueError):run(self.s,self.spec,p['approval_sha256'],True)
    def test_parallel_route_admission(self):
        q=dict(self.spec,preference='throughput',plan=[DOT,dict(DOT,id='e')])
        with patch('omega_scheduler.cpu_capacity',return_value=dict(effective_cpus=2)):
            p=preview(self.s,q)
            self.assertTrue(p['admissible']);self.assertEqual(p['route'],'parallel_cpu')
            self.assertFalse(p['parallel_speedup_measured'])
    def test_version_mismatch(self):
        with patch('omega_athena_skills.PRODUCT_VERSION','different'):
            self.assertIn('evaluation_product_version_changed',preview(self.s,self.spec)['reasons'])

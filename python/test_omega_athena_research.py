import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from omega_control import create_server
from omega_genesis import preview as hypothesis_preview
from omega_athena_evaluation import preview as eval_preview
from omega_athena_research import preview,run,assess
from omega_workbench import run_plan
from omega_genesis import _hash

def hypothesis(lower=11,upper=11,field='dot'):
    return dict(title='Dot prediction',hypothesis='The selected vectors have a fixed dot product.',
                assumptions=['Exact input vectors'],scope='Numerical only',
                plan=[dict(id='d',operation='dot',parameters=dict(left=[1,2],right=[3,4]))],
                predictions=[dict(operation_id='d',field=field,lower=lower,upper=upper,unit='1',condition='Fixed vectors')])

class ResearchTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.s=create_server(0,Path(t.name)/'db');self.addCleanup(self.s.server_close)
        self.s.autotune=Mock();self.s.autotune.snapshot.return_value=dict(profile='balanced',limits=dict(workers=2,batch_credit_limit=24),hardware=dict(available_bytes=4*1024**3))
        p=eval_preview(42,1)
        self.ev=self.s.athena_evaluation.run(self.s.autotune,42,1,p['approval_sha256'],True)['id']
    def spec(self,h=None):
        h=h or hypothesis();p=hypothesis_preview(h)
        self.s.genesis.register(h,p['id'],True,self.s.plan_budget)
        return dict(hypothesis_id=p['id'],evaluation=self.ev,source_checks=[],max_workers=1,preference='conservative')
    def execute(self,s):
        p=preview(self.s,s);self.assertTrue(p['admissible'])
        return run(self.s,s,p['approval_sha256'],True)
    def test_real_prediction_met(self):
        r=self.execute(self.spec())
        self.assertEqual(r['assessment']['conclusion'],'numerical_predictions_met')
        self.assertFalse(r['scientific_truth_proven']);self.assertTrue(r['original_report_saved'])
    def test_real_prediction_not_met(self):
        r=self.execute(self.spec(hypothesis(12,13)))
        self.assertEqual(r['assessment']['conclusion'],'numerical_prediction_not_met')
    def test_wrong_math_inconclusive(self):
        h=hypothesis();r=run_plan(h['plan'])
        r['report']['results'][0]['result']['dot']=999;r['sha256']=_hash(r['report'])
        self.assertEqual(assess(h,r,h['plan'])['conclusion'],'inconclusive')
    def test_unchecked_prediction_refused(self):
        p=preview(self.s,self.spec(hypothesis(field='unknown')))
        self.assertFalse(p['admissible']);self.assertIn('prediction_not_independently_checked',p['reasons'])
    def test_bibliography_requires_review(self):
        s=self.spec();s['source_checks']=['0'*64]
        with patch.object(self.s.athena_sources,'get',return_value=dict(report=dict(status='metadata_disagreement',refs=[]))):
            self.assertIn('bibliography_requires_review',preview(self.s,s)['reasons'])
    def test_consent_and_binding(self):
        s=self.spec();p=preview(self.s,s)
        with self.assertRaises(ValueError):run(self.s,s,p['approval_sha256'],False)
        with self.assertRaises(ValueError):run(self.s,s,'0'*64,True)
        self.assertEqual(self.s.store.history('plan'),[])
    def test_changed_hypothesis(self):
        a=self.spec();p=preview(self.s,a);b=self.spec(hypothesis(10,12))
        with self.assertRaises(ValueError):run(self.s,b,p['approval_sha256'],True)
    def test_missing_sources(self):
        s=self.spec();s['source_checks']=['0'*64]
        with self.assertRaises(ValueError):preview(self.s,s)

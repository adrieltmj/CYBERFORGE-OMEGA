import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from omega_control import create_server
from omega_unified_intelligence import UnifiedMissions,inventory
from omega_genesis import preview as hypothesis_preview
from omega_athena_evaluation import preview as evaluation_preview
from omega_neural_dataset import prepare_dataset,training_spec
from test_omega_neural_dataset import example,settings
from test_omega_athena_research import hypothesis

class UnifiedTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.s=create_server(0,Path(t.name)/'db');self.addCleanup(self.s.server_close)
        self.s.autotune=Mock();self.s.autotune.snapshot.return_value=dict(profile='workstation',
            limits=dict(workers=2,batch_credit_limit=24),hardware=dict(available_bytes=8*1024**3,effective_cpus=8))
        h=hypothesis();p=hypothesis_preview(h)
        self.s.genesis.register(h,p['id'],True,self.s.plan_budget)
        e=evaluation_preview(42,1)
        ev=self.s.athena_evaluation.run(self.s.autotune,42,1,e['approval_sha256'],True)['id']
        self.spec=dict(research=dict(hypothesis_id=p['id'],evaluation=ev,source_checks=[],max_workers=1,preference='conservative'),prediction=None)
        self.m=self.s.unified_missions
    def prepare(self):return self.m.prepare(self.s,self.spec)
    def execute(self,p,confirm=True):return self.m.run(self.s,p['ticket'],p['approval_sha256'],confirm)
    def model(self):
        d=prepare_dataset(example());self.s.datasets.register(example(),d['id'],True)
        p=training_spec(d,settings())['training']
        return self.s.neural.run(self.s.autotune,p['specification'],p['training_sha256'],True)['report']['artifact']['sha256']
    def test_all_five_real(self):
        key=self.model()
        self.spec['prediction']=dict(source='weights',key=key,rows=[[-2,0],[2,0]])
        p=self.prepare();self.assertTrue(p['admissible'])
        r=self.execute(p)
        self.assertEqual(r['state'],'completed')
        self.assertEqual(r['neural_prediction']['classes'],[0,1])
        self.assertEqual(len(r['steps']),5)
        self.assertEqual(r['research']['assessment']['conclusion'],'numerical_predictions_met')
        self.assertFalse(r['neural_prediction_is_evidence'])
        self.assertFalse(r['logos_synthesis']['sent'])
        self.assertFalse(r['model_weights_changed'])
        with self.assertRaises(ValueError):self.execute(p)
    def test_optional_prediction(self):
        r=self.execute(self.prepare())
        self.assertEqual(r['steps'][3]['state'],'not_requested')
        self.assertIsNone(r['neural_prediction'])
    def test_consent_and_expiry(self):
        clock=Mock(return_value=0);self.m=UnifiedMissions(clock)
        p=self.prepare()
        with self.assertRaises(ValueError):self.execute(p,False)
        clock.return_value=180
        with self.assertRaises(ValueError):self.execute(p)
        self.assertEqual(self.s.store.history('plan'),[])
    def test_approval_changed_by_reference(self):
        p=self.prepare();e=evaluation_preview(42,1)
        ev=self.s.athena_evaluation.run(self.s.autotune,42,1,e['approval_sha256'],True)['id']
        i=self.s.athena_improvement;q=i.preview(self.s.autotune,ev,'promote',None)
        i.register(self.s.autotune,ev,'promote',None,q['event']['sha256'],True)
        with self.assertRaises(ValueError):self.execute(p)
        self.assertIsNone(self.prepare()['ticket'])
    def test_missing_neural_artifact(self):
        self.spec['prediction']=dict(source='weights',key='0'*64,rows=[[1,0]])
        with self.assertRaises(ValueError):self.prepare()
    def test_no_external_training_route(self):
        self.spec['prediction']=dict(source='external',key='0'*64,rows=[[1,0]])
        with self.assertRaises(ValueError):self.prepare()
        self.assertEqual(len(inventory()['architectures']),5)
    def test_resource_pressure(self):
        p=self.prepare()
        self.s.autotune.snapshot.return_value=dict(limits=dict(workers=1),energy=dict(pause_long_work=True))
        with self.assertRaises(ValueError):self.execute(p)
        self.assertEqual(self.s.store.history('plan'),[])
    def test_wrong_digest(self):
        p=self.prepare()
        with self.assertRaises(ValueError):self.m.run(self.s,p['ticket'],'0'*64,True)
        self.assertEqual(self.s.store.history('plan'),[])

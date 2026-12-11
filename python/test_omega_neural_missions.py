import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from omega_control import create_server
from omega_cpu_policy import AdmissionPaused
from omega_neural_missions import NeuralMissions,run
from omega_neural_dataset import prepare_dataset
from omega_neural_checkpoint import preview as cp_preview
from test_omega_neural_dataset import example,settings
from test_omega_neural_transformer import example as transformer_example

def state(workers=2):
    return dict(profile='workstation',hardware=dict(available_bytes=8*1024**3,effective_cpus=8),
                limits=dict(workers=workers),energy=dict(batch_plan_limit=16),reasons=[])

class MissionsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.server=create_server(0,Path(self.tmp.name)/'db')
        self.server.autotune=Mock();self.server.autotune.snapshot.return_value=state()
        d=prepare_dataset(example());self.dataset=d['id']
        self.server.datasets.register(example(),self.dataset,True)
    def tearDown(self):
        self.server.server_close();self.tmp.cleanup()
    def prepare(self,goal,options):
        return self.server.neural_missions.prepare(self.server,dict(goal=goal,options=options))
    def execute(self,p,confirm=True):
        return run(self.server,p['ticket'],p['mission_sha256'],confirm)
    def dense(self):
        return self.prepare('train_corpus',dict(dataset_id=self.dataset,settings=settings()))
    def test_real_dense_and_prediction(self):
        p=self.dense();self.assertEqual(p['route'],'adaptive_dense');self.assertFalse(p['executed'])
        self.assertEqual(self.server.neural.history()['records'],[])
        with self.assertRaises(ValueError):self.execute(p,False)
        r=self.execute(p)
        self.assertTrue(r['result']['saved'])
        key=r['result']['report']['artifact']['sha256']
        with self.assertRaises(ValueError):self.execute(p)
        q=self.prepare('predict',dict(source='weights',key=key,rows=[[-2,0],[2,0]]))
        out=self.execute(q)
        self.assertEqual(out['result']['classes'],[0,1])
        self.assertFalse(out['automatic_fallback'])
    def test_changed_hardware_invalidates(self):
        p=self.dense()
        self.server.autotune.snapshot.return_value=dict(state(),profile='eco')
        with self.assertRaises(ValueError):self.execute(p)
        self.assertEqual(self.server.neural.history()['records'],[])
    def test_expiry_and_removed_corpus(self):
        clock=Mock(return_value=0);self.server.neural_missions=NeuralMissions(clock)
        p=self.dense();clock.return_value=300
        with self.assertRaises(ValueError):self.execute(p)
        p=self.dense();self.server.datasets.remove(self.dataset,True)
        with self.assertRaises(ValueError):self.execute(p)
    def test_resume_checkpoint(self):
        s=transformer_example();s['epochs']=2;p=cp_preview(s,2)
        c=self.server.checkpoints.start(s,2,p['training_sha256'],True)
        q=self.prepare('resume',dict(checkpoint_id=c['job_id'],workers=1,max_steps=1))
        self.assertEqual(q['route'],'serial_cpu')
        r=self.execute(q)
        self.assertEqual(r['result']['steps_applied'],1)
        self.assertEqual(self.server.checkpoints.get(c['job_id'])['steps'],1)
    def test_text_dispatch(self):
        from test_omega_neural_language import corpus,settings as language_settings
        d=corpus();self.server.datasets.register(d['specification'],d['id'],True)
        p=self.prepare('train_corpus',dict(dataset_id=d['id'],settings=language_settings()))
        self.assertEqual(p['route'],'corpus_transformer')
        r=self.execute(p)
        self.assertTrue(r['result']['report']['weights_changed'])
        self.assertIsNotNone(r['result']['bundle'])
    def test_external_explicit_no_fallback(self):
        o=dict(name='example:7b',prompt='Q',context=512,max_tokens=32,inspect_runtime=False)
        with patch('omega_neural_missions.external_preview') as preview:
            with self.assertRaises(ValueError):self.prepare('external',o)
            preview.assert_not_called()
            o['inspect_runtime']=True
            preview.return_value=dict(admission=dict(admitted=True),model=dict(name=o['name']),
                                      execution_sha256='a'*64,context=512,max_tokens=32)
            p=self.prepare('external',o)
            with patch('omega_neural_missions.external_run',return_value=dict(answer='test')) as call:
                r=self.execute(p);call.assert_called_once()
            self.assertEqual(r['route'],'ollama_inference')
    def test_no_ticket_when_paused_and_invalid_schema(self):
        self.server.autotune.snapshot.return_value=state(0)
        p=self.dense();self.assertFalse(p['admissible']);self.assertIsNone(p['ticket'])
        with self.assertRaises(ValueError):self.prepare('remote_training',{})
        with self.assertRaises(ValueError):self.prepare('predict',dict(source='weights',key='a'*64,rows=[],extra=1))

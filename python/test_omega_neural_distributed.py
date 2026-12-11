import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from omega_control import create_server
from omega_cpu_policy import AdmissionPaused
from omega_neural_checkpoint import preview as cp_preview,initial,advance
from omega_neural_distributed import preview,run,_parallel_batch
from test_omega_neural_transformer import example

def state(workers=2):
    return dict(limits=dict(workers=workers),hardware=dict(available_bytes=4*1024**3))

class DistributedTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.server=create_server(0,Path(self.tmp.name)/'db')
        self.store=self.server.checkpoints
        self.tuner=Mock();self.tuner.snapshot.return_value=state()
        self.spec=example();self.spec['epochs']=2
        p=cp_preview(self.spec,2)
        self.job=self.store.start(self.spec,2,p['training_sha256'],True)
    def tearDown(self):
        self.server.server_close();self.tmp.cleanup()
    def execute(self,p,confirm=True):
        return run(self.store,self.tuner,p['job_id'],p['checkpoint_sha256'],p['workers'],p['max_steps'],p['execution_sha256'],confirm)
    def test_real_spawn_matches_serial(self):
        c=self.store.get(self.job['job_id']);expected=advance(c,2,True)['checkpoint']
        p=preview(c,state(),2,2)
        self.assertTrue(p['admissible'])
        r=self.execute(p)
        self.assertEqual(r['backend'],'local_spawn_processes')
        self.assertEqual(self.store.get(c['job_id']),expected)
        self.assertFalse(r['remote_training'])
    def test_unknown_memory_and_worker_caps(self):
        c=self.store.get(self.job['job_id'])
        self.assertFalse(preview(c,state(1),2,1)['admissible'])
        self.assertFalse(preview(c,dict(limits=dict(workers=2)),2,1)['admissible'])
        self.assertFalse(preview(c,state(4),3,1)['admissible'])
        with self.assertRaises(ValueError):preview(c,state(),True,1)
    def test_consent_stale_and_changed_budget(self):
        c=self.store.get(self.job['job_id']);p=preview(c,state(),2,1)
        with self.assertRaises(ValueError):self.execute(p,False)
        with self.assertRaises(ValueError):self.execute(dict(p,execution_sha256='a'*64))
        self.tuner.snapshot.return_value=state(1)
        with self.assertRaises(AdmissionPaused):self.execute(p)
        self.assertEqual(self.store.get(c['job_id']),c)
        self.tuner.snapshot.return_value=state()
        q=preview(c,state(),1,1);self.execute(q)
        with self.assertRaises(ValueError):self.execute(p)
    def test_failed_worker_no_commit(self):
        c=self.store.get(self.job['job_id']);p=preview(c,state(),2,1)
        pool=Mock();pool.submit.return_value.result.side_effect=RuntimeError('worker failure')
        with patch('omega_neural_distributed.ProcessPoolExecutor') as factory:
            factory.return_value.__enter__.return_value=pool
            with self.assertRaises(ValueError):self.execute(p)
        self.assertEqual(self.store.get(c['job_id']),c)
    def test_pressure_before_commit(self):
        c=self.store.get(self.job['job_id'])
        def gradients(m,rows):
            yield m.graph(rows[0]['tokens'],rows[0]['target'])
            raise AdmissionPaused('pressure')
        r=advance(c,1,True,batch_gradients=gradients)
        self.assertTrue(r['resource_paused'])
        self.assertEqual(r['checkpoint'],c)
    def test_missing_or_extra_gradient_rejected(self):
        c=self.store.get(self.job['job_id'])
        with self.assertRaises(ValueError):advance(c,1,True,batch_gradients=lambda m,rows:[])
        with self.assertRaises(ValueError):advance(c,1,True,batch_gradients=lambda m,rows:[(1,[])])

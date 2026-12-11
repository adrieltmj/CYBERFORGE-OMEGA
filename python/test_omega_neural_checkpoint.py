import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from omega_control import create_server
from omega_backup import verify_database
from omega_cpu_policy import AdmissionPaused
from omega_neural_checkpoint import preview,initial,advance,validate,CheckpointStore,_seal
from omega_neural_transformer import predict
from test_omega_neural_transformer import example

class CheckpointTests(unittest.TestCase):
    def spec(self):
        s=example();s['epochs']=3;return s
    def test_exact_resume(self):
        p=preview(self.spec(),2);c=initial(p)
        full=advance(c,16,True)['checkpoint']
        mid=advance(c,1,True)['checkpoint']
        split=advance(mid,16,True)['checkpoint']
        self.assertEqual(full,split)
        self.assertEqual(full['steps'],6)
        self.assertEqual(full['epoch'],3)
    def test_interrupted_uncommitted_batch(self):
        p=preview(self.spec(),2);c=initial(p)
        gate=Mock(side_effect=[None,AdmissionPaused('pressure')])
        r=advance(c,3,True,admit=gate)
        self.assertTrue(r['resource_paused']);self.assertEqual(r['checkpoint'],c)
        self.assertEqual(advance(r['checkpoint'],16,True)['checkpoint'],advance(c,16,True)['checkpoint'])
    def test_accumulation_and_consent(self):
        p=preview(self.spec(),3);c=initial(p)
        self.assertEqual(p['steps_per_epoch'],2)
        commit=Mock();r=advance(c,2,True,commit=commit)
        self.assertEqual(commit.call_count,2)
        self.assertEqual(r['checkpoint']['epoch'],1)
        self.assertNotEqual(r['checkpoint']['weights'],c['weights'])
        with self.assertRaises(ValueError):advance(c,1,False)
        with self.assertRaises(ValueError):advance(c,17,True)
    def test_shape_cursor_tampering(self):
        c=initial(preview(self.spec(),2))
        for k,v in [('steps',1),('adam_v',[-1.]*len(c['weights'])),('weights',[])]:
            bad=_seal(dict(c,**{k:v}))
            with self.assertRaises(ValueError):validate(bad)
    def test_runtime_mismatch_blocks_resume(self):
        c=initial(preview(self.spec(),2))
        c=copy.deepcopy(c);c['configuration']['runtime']['version']=[99,0,0]
        from omega_genesis import _hash
        c['training_sha256']=_hash(c['configuration']);c=_seal(c)
        validate(c)
        with self.assertRaises(ValueError):advance(c,1,True)
    def test_persistent_reopen_export_and_stale(self):
        with tempfile.TemporaryDirectory() as tmp,create_server(0,Path(tmp)/'db') as server:
            p=preview(self.spec(),2);store=server.checkpoints
            r=store.start(self.spec(),2,p['training_sha256'],True)
            key=r['job_id'];tuner=Mock();tuner.snapshot.return_value={'limits':{'workers':1}}
            a=store.run(tuner,key,r['sha256'],1,True)['report']
            reopened=CheckpointStore(server.store)
            with self.assertRaises(ValueError):reopened.run(tuner,key,r['sha256'],1,True)
            b=reopened.run(tuner,key,a['sha256'],16,True)['report']
            self.assertTrue(b['complete'])
            artifact=reopened.export(key,True)['artifact']
            self.assertEqual(len(predict(artifact,[0,1])['probabilities']),2)
            self.assertFalse(reopened.evaluate(tuner,key,True)['weights_updated'])
            verify_database(Path(tmp)/'db')
            reopened.remove(key,b['sha256'],True)
            self.assertEqual(reopened.history()['records'],[])

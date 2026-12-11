import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import Mock
from omega_control import create_server
from omega_backup import verify_database
from omega_cpu_policy import AdmissionPaused
from omega_prometheus_extreme import prepare_training,train,validate_artifact
from omega_genesis import _hash

def example():
    return dict(widths=[2,4,2],seed=42,shuffle_seed=7,epochs=40,batch_size=2,rate=.03,
                train=[dict(features=[x,0],label=int(x>0)) for x in (-2,-1,1,2)],
                validation=[dict(features=[x,0],label=int(x>0)) for x in (-1.5,1.5)])

def run(s,**kw):
    return train(s,prepare_training(s)['training_sha256'],True,**kw)

class NeuralTests(unittest.TestCase):
    def test_real_training_and_determinism(self):
        s=example();p=prepare_training(s)
        self.assertEqual(p['parameters'],22)
        self.assertFalse(p['executed'])
        r=run(s)
        self.assertTrue(r['weights_changed'])
        self.assertEqual(r['optimizer_steps'],80)
        self.assertLess(r['after']['train']['cross_entropy'],r['before']['train']['cross_entropy'])
        self.assertEqual(r['after']['validation']['accuracy'],1)
        self.assertEqual(r,run(s))
        validate_artifact(r['artifact'])
    def test_validation_does_not_update_weights(self):
        s=example();a=run(s)
        for row in s['validation']:row['label']=1-row['label']
        b=run(s)
        self.assertEqual(a['artifact']['weights'],b['artifact']['weights'])
        self.assertNotEqual(a['after']['validation'],b['after']['validation'])
    def test_invalid_spec(self):
        s=example();s['validation'][0]['features']=[-1,-0.]
        with self.assertRaises(ValueError):prepare_training(s)
        s=example();s['widths']=[2,17,2]
        with self.assertRaises(ValueError):prepare_training(s)
        s=example();s['rate']=True
        with self.assertRaises(ValueError):prepare_training(s)
        s=example();s['train'][0]['features']=[float('nan'),0]
        with self.assertRaises(ValueError):prepare_training(s)
    def test_consent_binding(self):
        s=example();p=prepare_training(s);gate=Mock()
        with self.assertRaises(ValueError):train(s,p['training_sha256'],False,admit=gate)
        s['epochs']=41
        with self.assertRaises(ValueError):train(s,p['training_sha256'],True,admit=gate)
        gate.assert_not_called()
    def test_pause_returns_partial_weights(self):
        r=run(example(),admit=Mock(side_effect=[None]*7+[AdmissionPaused('pressure')]))
        self.assertTrue(r['resource_paused'])
        self.assertEqual(r['optimizer_steps'],1)
        self.assertEqual(r['epochs_completed'],0)
        self.assertIsNone(r['after'])
        self.assertFalse(r['artifact']['training_complete'])
        self.assertFalse(r['artifact']['resumable_optimizer_state'])
    def test_artifact_shape_even_with_rehash(self):
        a=run(example())['artifact'];a['weights'].pop()
        a.pop('sha256');a['sha256']=_hash(a)
        with self.assertRaises(ValueError):validate_artifact(a)
    def test_archive_and_inference(self):
        with tempfile.TemporaryDirectory() as tmp,create_server(0,Path(tmp)/'db') as server:
            tuner=Mock();tuner.snapshot.return_value={'limits':{'workers':1}}
            s=example();h=prepare_training(s)['training_sha256'];store=server.neural
            r=store.run(tuner,s,h,True);self.assertTrue(r['saved'])
            key=r['report']['artifact']['sha256']
            self.assertEqual(store.predict(key,[[-1.5,0],[1.5,0]])['classes'],[0,1])
            self.assertTrue(store.run(tuner,s,h,True)['duplicate'])
            verify_database(Path(tmp)/'db')
            with closing(server.store.connect()) as db,db:
                db.execute('UPDATE omega_neural_weights SET payload=? WHERE id=?',('{}',key))
            with self.assertRaises(ValueError):verify_database(Path(tmp)/'db')
            store.remove(key,True);self.assertEqual(store.history()['records'],[])

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from omega_control import create_server
from omega_backup import verify_database
from omega_cpu_policy import AdmissionPaused
from omega_neural_dataset import prepare_dataset,training_spec
from omega_neural_continual import _gate,validate_track,seal,ContinualStore

def dataset(offset):
    return dict(title='Synthetic '+str(offset),kind='numeric',source='Local',license='Example',seed=42,
                rows=[dict(features=[x,offset],label=int(x>0)) for x in (-5,-4,-3,-2,-1,1,2,3,4,5)])
def settings():
    return dict(epochs=10,batch_size=2,rate=.01,seed=42)

class ContinualTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.server=create_server(0,Path(self.tmp.name)/'db')
        self.d=self.server.datasets;self.c=self.server.continual
        self.t=Mock();self.t.snapshot.return_value={'limits':{'workers':1}}
        self.base=self.register(dataset(0));self.new=self.register(dataset(.1))
        p=training_spec(self.d.get(self.base),dict(widths=[2,4,2],seed=42,shuffle_seed=7,epochs=1,batch_size=2,rate=.01))['training']
        a=self.server.neural.run(self.t,p['specification'],p['training_sha256'],True)['report']['artifact']
        self.a=a['sha256']
        self.track=self.c.start(self.server.neural,self.d,self.a,self.base,True)
    def tearDown(self):
        self.server.server_close();self.tmp.cleanup()
    def register(self,s):
        r=prepare_dataset(s);self.d.register(s,r['id'],True);return r['id']
    def prepare(self):
        return self.c.preview(self.d,self.track['job_id'],self.new,settings())
    def execute(self,p,confirm=True):
        return self.c.run(self.d,self.t,p['job_id'],self.new,settings(),p['improvement_sha256'],confirm)
    def test_replay_real_training_and_rollback(self):
        p=self.prepare()
        self.assertEqual(p['replay_rows'],6);self.assertEqual(p['new_rows'],6)
        r=self.execute(p);self.assertGreater(r['optimizer_steps'],0)
        self.assertTrue(r['active_unchanged'])
        key=self.track['job_id'];old=self.track['active'];c=self.c.get(key)
        self.assertEqual(c['active'],old)
        self.assertIsNotNone(r['saved_version'])
        v=r['saved_version'];self.assertEqual(len(c['versions']),2)
        a=self.c.predict(key,[[-2,0],[2,0]])
        self.c.activate(key,v,c['sha256'],True)
        self.assertEqual(self.c.predict(key,[[-2,0]])['version'],v)
        self.c.activate(key,old,self.c.get(key)['sha256'],True)
        self.assertEqual(self.c.predict(key,[[-2,0],[2,0]]),a)
        verify_database(Path(self.tmp.name)/'db')
    def test_gate_rejects_old_regression(self):
        def m(loss,acc):return dict(cross_entropy=loss,accuracy=acc,rows=2)
        a={self.base:m(.2,1),self.new:m(1,.5)}
        b={self.base:m(.3,1),self.new:m(.2,1)}
        self.assertFalse(_gate(a,b,[self.base,self.new])[0]['passed'])
        p=self.prepare()
        with patch('omega_neural_continual._compute',return_value=dict(before=a,after=b,steps=1,paused=False,weights=[0.]*22)):
            r=self.execute(p)
        self.assertIsNone(r['saved_version'])
        self.assertEqual(len(self.c.get(self.track['job_id'])['versions']),1)
    def test_overlap_and_consent(self):
        key=self.track['job_id'];s=dataset(0);s['title']='Copy'
        dup=self.register(s)
        with self.assertRaises(ValueError):self.c.preview(self.d,key,dup,settings())
        p=self.prepare()
        with self.assertRaises(ValueError):self.execute(p,False)
        with self.assertRaises(ValueError):self.execute(dict(p,improvement_sha256='a'*64))
    def test_pause_no_candidate(self):
        p=self.prepare();self.t.snapshot.side_effect=[{'limits':{'workers':1}}, {'limits':{'workers':0}}]
        # Use explicit gate failure rather than dependence on hardware fixture details.
        with patch('omega_neural_continual.check_admission',side_effect=[None,AdmissionPaused('pressure')]):
            r=self.execute(p)
        self.assertTrue(r['resource_paused']);self.assertIsNone(r['saved_version'])
    def test_storage_and_stale_activation(self):
        key=self.track['job_id'];r=self.c.get(key)
        bad=seal(dict(r,active='a'*64))
        with self.assertRaises(ValueError):validate_track(bad)
        reopened=ContinualStore(self.server.store)
        self.assertEqual(reopened.get(key),r)
        with self.assertRaises(ValueError):reopened.activate(key,r['active'],'a'*64,True)
        reopened.remove(key,r['sha256'],True)
        self.assertEqual(reopened.history()['records'],[])

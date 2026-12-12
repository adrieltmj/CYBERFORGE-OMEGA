import unittest
from unittest.mock import Mock
from omega_hypercore_gpu import inspect,qualify,EXPECTED
from omega_cpu_policy import AdmissionPaused

def state():return {'limits':{'workers':1},'hardware':{'available_bytes':4*1024**3}}
def caps():
    return {'available':True,'runtime':'cuda','torch_version':'fixture','devices':[
        {'index':0,'name':'fixture','total_bytes':2*1024**3,'free_bytes':1024**3,'compute_capability':[8,0]}]}
def result():
    return {'backend':'torch_gpu','device':0,'precision':'float64',
            'verification':'full_python_crosscheck','values':EXPECTED}
class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.t=Mock();self.t.snapshot.return_value=state()
        self.probe=Mock(side_effect=caps);self.compute=Mock(side_effect=lambda *a,**k:result())
    def preview(self):return inspect(self.t.snapshot(),probe=self.probe)
    def run_probe(self,p,confirm=True):
        return qualify(self.t,0,64,p['qualification_sha256'],confirm,probe=self.probe,compute=self.compute)
    def test_verified(self):
        p=self.preview();self.assertFalse(p['fp64_verified'])
        r=self.run_probe(p);self.assertTrue(r['fp64_verified']);self.assertFalse(r['certification'])
        self.compute.assert_called_once()
    def test_consent(self):
        with self.assertRaises(ValueError):self.run_probe(self.preview(),False)
        self.compute.assert_not_called()
    def test_mobile_no_probe(self):
        s=state();s['mobile_runtime']={}
        self.assertFalse(inspect(s,probe=self.probe)['admissible']);self.probe.assert_not_called()
    def test_pressure(self):
        s=state();s['hardware']['available_bytes']=0
        self.assertFalse(inspect(s,probe=self.probe)['admissible']);self.probe.assert_not_called()
    def test_runtime_missing(self):
        self.probe.side_effect=None;self.probe.return_value={'available':False,'devices':[]}
        self.assertFalse(self.preview()['admissible'])
    def test_identity_change(self):
        p=self.preview();c=caps();c['devices'][0]['name']='changed'
        self.probe.side_effect=None;self.probe.return_value=c
        with self.assertRaises(ValueError):self.run_probe(p)
        self.compute.assert_not_called()
    def test_wrong_result(self):
        p=self.preview();r=result();r['values']=[[0.,0.],[0.,0.]]
        self.compute.side_effect=None;self.compute.return_value=r
        with self.assertRaises(ValueError):self.run_probe(p)
    def test_fallback_refused(self):
        p=self.preview();r=result();r['backend']='python_cpu'
        self.compute.side_effect=None;self.compute.return_value=r
        with self.assertRaises(ValueError):self.run_probe(p)
    def test_insufficient_device_memory(self):
        c=caps();c['devices'][0]['free_bytes']=1024
        self.probe.side_effect=None;self.probe.return_value=c
        self.assertFalse(self.preview()['admissible'])

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from omega_hypercore_threads import thread_limit,preview,run
from omega_cpu_policy import AdmissionPaused

def state():
    return dict(profile='performance',limits={'workers':1},hardware={'effective_cpus':8,'available_bytes':4*1024**3},
        mobile_runtime={'signals':{'thermal_status':0,'power_save':False,'low_memory':False}})
SPEC=dict(left=[[1,2],[3,4],[5,6]],right=[[2],[1]],workers=2)
class ThreadTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.path=Path(t.name)/'binary';self.path.write_bytes(b'fixture')
        self.access=patch('omega_hypercore_threads.os.access',return_value=True);self.access.start();self.addCleanup(self.access.stop)
        self.t=Mock();self.t.snapshot.return_value=state()
        self.runner=Mock(return_value=Mock(stdout=json.dumps(dict(rows=3,cols=1,workers_used=2,values=[4,10,16]))))
    def preview(self):return preview(SPEC,self.t.snapshot(),path=self.path)
    def execute(self,p,confirm=True):return run(self.t,SPEC,p['execution_sha256'],confirm,path=self.path,runner=self.runner)
    def test_mobile_native_not_python(self):
        self.assertEqual(thread_limit(state()),3)
        p=self.preview();self.assertTrue(p['admissible'])
        r=self.execute(p);self.assertEqual(r['values'],[[4],[10],[16]])
        self.assertEqual(r['workers_reported'],2);self.assertEqual(r['python_processes_spawned'],0)
    def test_thermal_cap(self):
        s=state();s['mobile_runtime']['signals']['thermal_status']=2
        self.assertEqual(thread_limit(s),1);self.assertFalse(preview(SPEC,s,path=self.path)['admissible'])
    def test_unknown_memory(self):
        s=state();s['hardware']['available_bytes']=None
        with self.assertRaises(AdmissionPaused):thread_limit(s)
    def test_native_worker_reserve_boundary(self):
        s=state()
        for mib in (511,512,575):
            s['hardware']['available_bytes']=mib*1024**2
            with self.assertRaises(AdmissionPaused):thread_limit(s)
        s['hardware']['available_bytes']=576*1024**2
        self.assertEqual(thread_limit(s),1)
        s['hardware']['available_bytes']=640*1024**2
        self.assertEqual(thread_limit(s),2)
    def test_consent(self):
        with self.assertRaises(ValueError):self.execute(self.preview(),False)
        self.runner.assert_not_called()
    def test_binary_change(self):
        p=self.preview();self.path.write_bytes(b'changed')
        with self.assertRaises(ValueError):self.execute(p)
        self.runner.assert_not_called()
    def test_wrong_worker_report(self):
        p=self.preview();self.runner.return_value.stdout=json.dumps(dict(rows=3,cols=1,workers_used=3,values=[4,10,16]))
        with self.assertRaises(ValueError):self.execute(p)
    def test_wrong_result(self):
        p=self.preview();self.runner.return_value.stdout=json.dumps(dict(rows=3,cols=1,workers_used=2,values=[4,10,99]))
        with self.assertRaises(ValueError):self.execute(p)
    def test_pressure_after_compute(self):
        p=self.preview()
        def pressure(*a,**k):
            s=state();s['energy']={'pause_long_work':True};self.t.snapshot.return_value=s
            return Mock(stdout='{}')
        self.runner.side_effect=pressure
        with self.assertRaises(AdmissionPaused):self.execute(p)

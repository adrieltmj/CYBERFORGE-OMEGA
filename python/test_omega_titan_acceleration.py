import unittest
from unittest.mock import Mock,patch
from omega_cpu_policy import AdmissionPaused
from omega_titan_acceleration import preview,run

def spec(**kw):
    return dict(dict(left=[[1,2]],right=[[3],[4]],backend='cpu',device=None,
                memory_mib=64,repeats=1,compare=False),**kw)
def state():
    return dict(limits=dict(workers=1),hardware=dict(available_bytes=4*1024**3))
def tuner():
    t=Mock();t.snapshot.return_value=state();return t
def caps(free=1024**3):
    return dict(available=True,runtime='cuda',torch_version='test',devices=[
        dict(index=0,name='fixture',total_bytes=2*1024**3,free_bytes=free,compute_capability=[8,0])])

class AccelerationTests(unittest.TestCase):
    def test_cpu_no_runtime(self):
        with patch('omega_titan_acceleration.gpu_capabilities') as probe:
            p=preview(spec(),state())
            r=run(tuner(),spec(),p['execution_sha256'],True)
            probe.assert_not_called()
        self.assertEqual(r['values'],[[11.]])
        self.assertEqual(r['backend'],'python_cpu')

    def test_no_device_no_fallback(self):
        q=spec(backend='gpu')
        with patch('omega_titan_acceleration.gpu_capabilities',return_value=dict(available=False,devices=[])):
            p=preview(q,state());self.assertFalse(p['admissible'])
            with self.assertRaises(AdmissionPaused):run(tuner(),q,p['execution_sha256'],True)

    def test_vram_and_device_selection(self):
        with patch('omega_titan_acceleration.gpu_capabilities',return_value=caps()):
            p=preview(spec(backend='gpu'),state())
            self.assertTrue(p['admissible']);self.assertEqual(p['device'],0)
            self.assertFalse(preview(spec(backend='gpu',device=1),state())['admissible'])
        with patch('omega_titan_acceleration.gpu_capabilities',return_value=caps(1024)):
            self.assertFalse(preview(spec(backend='gpu',device=0),state())['admissible'])

    def test_thermal_pressure(self):
        s=state();s['energy']={'pause_long_work':True}
        with patch('omega_titan_acceleration.gpu_capabilities') as probe:
            self.assertFalse(preview(spec(backend='gpu'),s)['admissible'])
            probe.assert_not_called()

    def test_confirmation_and_device_change(self):
        q=spec(backend='gpu')
        with patch('omega_titan_acceleration.gpu_capabilities',return_value=caps()):
            p=preview(q,state())
            with self.assertRaises(ValueError):run(tuner(),q,p['execution_sha256'],False)
        changed=caps();changed['devices'][0]['name']='changed'
        with patch('omega_titan_acceleration.gpu_capabilities',return_value=changed):
            with self.assertRaises(ValueError):run(tuner(),q,p['execution_sha256'],True)

    def test_comparison_and_backend_guard(self):
        q=spec(backend='gpu',compare=True,repeats=2)
        def compute(a,b,backend,**kw):
            return dict(values=[[11.]],backend='torch_gpu' if backend=='gpu' else 'python_cpu',
                        verification='full_python_crosscheck' if backend=='gpu' else 'compensated_sum')
        with patch('omega_titan_acceleration.gpu_capabilities',return_value=caps()),patch('omega_titan_acceleration.gpu_matmul',side_effect=compute):
            p=preview(q,state());r=run(tuner(),q,p['execution_sha256'],True)
            self.assertEqual(len(r['cpu_seconds']),2);self.assertEqual(len(r['elapsed_seconds']),2)
        with patch('omega_titan_acceleration.gpu_capabilities',return_value=caps()),patch('omega_titan_acceleration.gpu_matmul',return_value=dict(values=[[11.]],backend='python_cpu')):
            with self.assertRaises(ValueError):run(tuner(),q,p['execution_sha256'],True)

    def test_invalid_spec(self):
        for q in [spec(backend='auto'),spec(device=0),spec(repeats=2),spec(compare=True),spec(memory_mib=257)]:
            with self.assertRaises(ValueError):preview(q,state())

    def test_real_device_if_available(self):
        from omega_gpu import gpu_capabilities
        if not gpu_capabilities()['available']:self.skipTest('physical GPU unavailable')
        q=spec(backend='gpu',compare=True)
        p=preview(q,state())
        if not p['admissible']:self.skipTest('GPU memory admission')
        r=run(tuner(),q,p['execution_sha256'],True)
        self.assertEqual(r['values'],[[11.]])
        self.assertEqual(r['backend'],'torch_gpu')

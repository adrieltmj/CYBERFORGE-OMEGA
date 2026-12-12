import unittest
from unittest.mock import Mock
from omega_hypercore_mobile import evaluate,normalize,constrain_hardware,MIB
from omega_autotune import AutoTuner,GIB
from omega_cpu_policy import check_admission,AdmissionPaused

def healthy():
    return dict(available_bytes=5*GIB,total_bytes=8*GIB,threshold_bytes=256*MIB,
        low_memory=False,thermal_status=0,power_save=False,battery_percent=90,plugged=True)

class HypercoreTests(unittest.TestCase):
    def setUp(self):
        self.now=0;self.signal=healthy()
        self.sampler=Mock();self.sampler.sample.return_value={'cpu_soc_temperature_c':45}
        self.host=lambda s:dict(effective_cpus=16,total_bytes=16*GIB,available_bytes=8*GIB)
        self.tuner=AutoTuner(self.sampler,self.host,lambda:self.now)
    def tick(self):
        self.now+=4;return self.tuner.snapshot()
    def test_single_worker_consistency(self):
        state=self.tuner.configure_mobile(lambda:self.signal)
        self.assertEqual(state['limits']['workers'],1)
        self.assertEqual(state['cpu_resources']['workers'],1)
        self.assertLessEqual(state['limits']['batch_credit_limit'],48)
        self.assertEqual(state['hardware']['total_bytes'],8*GIB)
        self.assertEqual(state['hardware']['available_bytes'],5*GIB)
    def test_critical_os_thermal(self):
        self.tuner.configure_mobile(lambda:self.signal);self.signal['thermal_status']=4
        state=self.tick()
        self.assertEqual(state['profile'],'eco')
        with self.assertRaises(AdmissionPaused):check_admission(state)
    def test_memory_threshold_and_os_flag(self):
        for changes in (dict(available_bytes=128*MIB),dict(low_memory=True),
                        dict(available_bytes=2*GIB,threshold_bytes=3*GIB)):
            d=healthy();d.update(changes)
            self.assertTrue(evaluate(lambda:d)['pause_reasons'])
    def test_power_save_and_critical_battery(self):
        self.signal.update(power_save=True,plugged=False,battery_percent=9)
        state=self.tuner.configure_mobile(lambda:self.signal)
        self.assertEqual(state['profile'],'eco')
        self.assertIn('android_battery_critical',state['energy']['pause_reasons'])
    def test_failure_is_conservative(self):
        def bad():raise RuntimeError('sensor unavailable')
        state=self.tuner.configure_mobile(bad)
        self.assertIn(state['profile'],('eco','balanced'))
        self.assertEqual(state['mobile_runtime']['source'],'unavailable')
        self.assertEqual(state['limits']['workers'],1)
    def test_never_raise_host_limit(self):
        h=dict(available_bytes=256*MIB,total_bytes=GIB)
        self.assertEqual(constrain_hardware(h,normalize(healthy())),h)
    def test_invalid_values(self):
        d=normalize(dict(thermal_status=True,available_bytes=-1,battery_percent=float('nan')))
        self.assertIsNone(d['thermal_status']);self.assertIsNone(d['available_bytes']);self.assertIsNone(d['battery_percent'])
    def test_recovery_hysteresis(self):
        self.tuner.configure_mobile(lambda:self.signal)
        self.signal['power_save']=True;self.assertEqual(self.tick()['profile'],'eco')
        self.signal['power_save']=False
        self.assertEqual(self.tick()['profile'],'eco');self.assertEqual(self.tick()['profile'],'eco')
        self.assertEqual(self.tick()['profile'],'balanced')
    def test_desktop_unchanged(self):
        self.assertEqual(self.tuner.snapshot()['limits']['workers'],15)
        self.assertNotIn('mobile_runtime',self.tuner.snapshot())

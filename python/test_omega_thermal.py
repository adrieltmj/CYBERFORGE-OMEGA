import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from omega_thermal import ThermalGovernor,MAX_SAMPLES
from omega_autotune import AutoTuner,GIB
from omega_elastic import _pressure
from test_omega_release import running


class ThermalTests(unittest.TestCase):
    def test_prediction_before_critical(self):
        g=ThermalGovernor()
        self.assertIsNone(g.observe(60,0)['trend_c_per_min'])
        g.observe(63,3)
        v=g.observe(66,6)
        self.assertEqual(v['trend_c_per_min'],60)
        self.assertEqual(v['projected_20s_c'],86)
        self.assertEqual(v['reason'],'rising_temperature')
        self.assertEqual(v['profile_cap'],1)
        self.assertFalse(v['pause_long_work'])

    def test_cooldown_requires_distinct_measurements(self):
        g=ThermalGovernor()
        self.assertTrue(g.observe(82,0)['pause_long_work'])
        self.assertTrue(g.observe(69,3)['pause_long_work'])
        for i in range(10):
            v=g.observe(69,3)
            self.assertEqual(v['cooldown_samples'],1)
        self.assertTrue(g.observe(69,6)['pause_long_work'])
        self.assertFalse(g.observe(69,9)['pause_long_work'])

    def test_missing_sensor_does_not_release_latch(self):
        g=ThermalGovernor()
        self.assertEqual(g.observe(None,0)['profile_cap'],1)
        g.observe(90,3)
        g.observe(60,6)
        v=g.observe(None,9)
        self.assertTrue(v['pause_long_work'])
        self.assertIsNone(v['temperature_c'])
        self.assertIsNone(v['trend_c_per_min'])
        self.assertEqual(v['cooldown_samples'],0)
        for t in (12,15): self.assertTrue(g.observe(60,t)['pause_long_work'])
        self.assertFalse(g.observe(60,18)['pause_long_work'])

    def test_boundaries_and_history(self):
        g=ThermalGovernor()
        self.assertEqual(g.observe(72,0)['profile_cap'],2)
        self.assertEqual(g.observe(78,3)['profile_cap'],0)
        self.assertTrue(g.observe(82,6)['pause_long_work'])
        for i in range(100):
            v=g.observe(75,9+i*3)
        self.assertLessEqual(v['sample_count'],MAX_SAMPLES)
        self.assertTrue(v['pause_long_work'])
        v=g.observe(60,1000)
        self.assertEqual(v['sample_count'],1)
        self.assertTrue(v['pause_long_work'])
        self.assertEqual(v['cooldown_samples'],1)

    def test_integration_pauses_and_preserves_manual_mode(self):
        now=[0];sensor=Mock()
        sensor.sample.return_value=dict(cpu_soc_temperature_c=85)
        tuner=AutoTuner(sensor,lambda _:dict(effective_cpus=32,total_bytes=32*GIB,available_bytes=16*GIB),lambda:now[0])
        self.assertTrue(_pressure(tuner.snapshot()))
        plan=[dict(id='a',operation='dot',parameters=dict(left=[2],right=[3]))]
        with patch('omega_autotune.run_plan') as solver:
            with self.assertRaises(ValueError): tuner.execute(plan,budget=128)
            solver.assert_not_called()
        sensor.sample.return_value=dict(cpu_soc_temperature_c=69)
        now[0]=3
        self.assertTrue(tuner.snapshot()['energy']['pause_long_work'])
        # Preference changes cannot skip cooldown or manufacture samples.
        for _ in range(5):
            self.assertTrue(tuner.set_energy_mode('performance')['energy']['pause_long_work'])
        for t in (6,9):
            now[0]=t
            state=tuner.snapshot()
        self.assertFalse(state['thermal']['pause_long_work'])
        self.assertEqual(tuner.execute(plan,budget=128,mode='serial')['report']['results'][0]['result']['dot'],6)

    def test_http_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            with running(Path(tmp)/'db') as req:
                thermal=req('/api/thermal')
                self.assertEqual(thermal['policy'],'thermal_trend_v1')
                self.assertLessEqual(thermal['sample_count'],MAX_SAMPLES)
                self.assertIn('thermal',req('/api/live')['autotune'])

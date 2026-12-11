import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from omega_energy import energy_policy
from omega_hardware_live import HardwareSampler
from omega_autotune import AutoTuner,GIB
from test_omega_release import running


class EnergyTests(unittest.TestCase):
    def test_battery_and_external_policy(self):
        s=dict(power_source='battery',battery_percent=80)
        self.assertEqual(energy_policy(s)['profile_cap'],2)
        s['battery_percent']=35
        self.assertEqual(energy_policy(s)['profile_cap'],1)
        s['battery_percent']=9
        self.assertTrue(energy_policy(s,'performance')['pause_long_work'])
        s['power_source']='external'
        self.assertFalse(energy_policy(s)['pause_long_work'])
        self.assertEqual(energy_policy(s)['profile_cap'],0)
        self.assertTrue(energy_policy(dict(cpu_soc_temperature_c=83))['pause_long_work'])
        self.assertEqual(energy_policy({},'eco')['profile_cap'],0)
        self.assertEqual(energy_policy({})['profile_cap'],3)
        with self.assertRaises(ValueError): energy_policy({},'unlimited')

    def test_real_sensor_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            def put(path,value):
                f=root/'sys/class/power_supply'/path
                f.parent.mkdir(parents=True,exist_ok=True)
                f.write_text(value,encoding='ascii')
            put('BAT0/type','Battery');put('BAT0/status','Discharging')
            put('BAT0/capacity','75');put('BAT0/power_now','2500000')
            put('BAT0/energy_now','18000000')
            put('AC/type','Mains');put('AC/online','0')
            state=HardwareSampler(root).sample()
            self.assertEqual(state['power_source'],'battery')
            self.assertEqual(state['battery_reported_power_w'],2.5)
            self.assertEqual(state['battery_reported_energy_wh'],18)
            self.assertIs(state['external_power_online'],False)
            put('BAT0/status','Charging');put('AC/online','1')
            self.assertEqual(HardwareSampler(root).sample()['power_source'],'external')
            put('BAT1/type','Battery');put('BAT1/status','Charging')
            self.assertIsNone(HardwareSampler(root).sample()['battery_reported_power_w'])

    def test_unknown_sensors(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=HardwareSampler(Path(tmp)).sample()
            self.assertEqual(s['power_source'],'unknown')
            self.assertIsNone(s['external_power_online'])
            self.assertIsNone(s['battery_reported_power_w'])
            self.assertEqual(s['battery_devices'],0)

    def test_governor_and_protection(self):
        sensor=Mock();sensor.sample.return_value=dict(power_source='battery',battery_percent=35)
        host=lambda _:dict(effective_cpus=32,total_bytes=32*GIB,available_bytes=16*GIB)
        tuner=AutoTuner(sensor,host)
        self.assertEqual(tuner.snapshot()['profile'],'balanced')
        self.assertEqual(tuner.set_energy_mode('eco')['profile'],'eco')
        sensor.sample.return_value=dict(power_source='battery',battery_percent=5)
        self.assertTrue(tuner.set_energy_mode('performance')['energy']['pause_long_work'])
        plan=[dict(id='a',operation='dot',parameters=dict(left=[2],right=[3]))]
        with patch('omega_autotune.run_plan') as execute:
            with self.assertRaises(ValueError): tuner.execute(plan,budget=128)
            execute.assert_not_called()

    def test_http_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            with running(Path(tmp)/'db') as req:
                self.assertEqual(req('/api/energy')['energy']['mode'],'auto')
                result=req('/api/energy/mode',{'mode':'eco'})
                self.assertEqual(result['profile'],'eco')
                self.assertEqual(result['limits']['workers'],1)
                self.assertEqual(req('/api/live')['autotune']['energy']['mode'],'eco')

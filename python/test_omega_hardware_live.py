import tempfile
import unittest
from pathlib import Path
from omega_hardware_live import HardwareSampler


class HardwareLiveTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.now=0
        self.sampler=HardwareSampler(self.root,clock=lambda:self.now)

    def put(self,name,value):
        path=self.root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(value,encoding='ascii')

    def test_measured_and_cached_values(self):
        self.put('proc/stat','cpu 10 0 10 80 0 0 0 0 0 0\n')
        self.put('proc/meminfo','MemTotal: 1024 kB\nMemAvailable: 512 kB\n')
        self.put('sys/class/thermal/thermal_zone0/type','cpu-thermal')
        self.put('sys/class/thermal/thermal_zone0/temp','45000')
        self.put('sys/class/power_supply/BAT0/type','Battery')
        self.put('sys/class/power_supply/BAT0/capacity','19')
        self.put('sys/class/drm/card0/device/gpu_busy_percent','37')
        a=self.sampler.sample()
        self.assertIsNone(a['host_cpu_percent'])
        self.assertEqual(a['host_memory_available_bytes'],524288)
        self.assertEqual(a['cpu_soc_temperature_c'],45)
        self.assertEqual(a['battery_percent'],19)
        self.assertEqual(a['gpu_percent'],37)
        self.put('proc/stat','cpu 30 0 20 150 0 0 0 0 0 0\n')
        self.now=1
        self.assertEqual(self.sampler.sample(),a)
        self.now=4
        self.assertEqual(self.sampler.sample()['host_cpu_percent'],30)
        a['gpu_percent']=99
        self.assertEqual(self.sampler.sample()['gpu_percent'],37)

    def test_missing_and_invalid(self):
        self.put('proc/stat','invalid')
        self.put('proc/meminfo','MemTotal: 1 kB\nMemAvailable: 2 kB\n')
        self.put('sys/class/thermal/thermal_zone0/type','cpu')
        self.put('sys/class/thermal/thermal_zone0/temp','999999')
        self.put('sys/class/power_supply/BAT0/type','Battery')
        self.put('sys/class/power_supply/BAT0/capacity','101')
        self.put('sys/class/drm/card0/device/gpu_busy_percent','nan')
        sample=self.sampler.sample()
        self.assertEqual(sample['power_source'],'unknown')
        self.assertEqual(sample['battery_devices'],1)
        self.assertTrue(all(v is None for k,v in sample.items() if k not in ('power_source','battery_devices')))

    def test_counter_reset_and_sensor_scope(self):
        self.put('proc/stat','cpu 10 0 10 80\n')
        self.put('sys/class/thermal/thermal_zone0/type','battery')
        self.put('sys/class/thermal/thermal_zone0/temp','42000')
        self.put('sys/class/drm/card0-HDMI-A-1/device/gpu_busy_percent','80')
        self.sampler.sample()
        self.put('proc/stat','cpu 1 0 1 8\n')
        self.now=4
        v=self.sampler.sample()
        self.assertIsNone(v['host_cpu_percent'])
        self.assertIsNone(v['cpu_soc_temperature_c'])
        self.assertIsNone(v['gpu_percent'])

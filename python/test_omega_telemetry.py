import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from omega_telemetry import Telemetry, resident_bytes


class TelemetryTests(unittest.TestCase):
    def test_cpu_interval(self):
        wall=iter([10.,12.,13.]); cpu=iter([1.,2.,4.])
        t=Telemetry(lambda:next(wall),lambda:next(cpu))
        self.assertIsNone(t.sample('/missing')['process_cpu_percent'])
        self.assertEqual(t.sample('/missing')['process_cpu_percent'],50.)
        self.assertEqual(t.sample('/missing')['process_cpu_percent'],200.)

    def test_zero_interval(self):
        t=Telemetry(lambda:1.,lambda:1.)
        t.sample('/missing')
        self.assertIsNone(t.sample('/missing')['process_cpu_percent'])

    def test_storage(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'db'; p.write_bytes(b'1234')
            s=Telemetry().sample(p)
            self.assertEqual(s['db_file_bytes'],4)
            self.assertIsNone(s['gpu_percent'])

    def test_unavailable(self):
        with patch('builtins.open',side_effect=OSError):
            self.assertIsNone(resident_bytes())
        self.assertIsNone(Telemetry().sample('/missing')['db_file_bytes'])

    def test_rss_parsing(self):
        from io import StringIO
        with patch('builtins.open',return_value=StringIO('Name: python\nVmRSS: 123 kB\n')):
            self.assertEqual(resident_bytes(),125952)

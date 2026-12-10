import unittest
from unittest.mock import patch
from omega_platform_check import readiness, _probe, _sqlite, _loopback


class PlatformCheckTests(unittest.TestCase):
    def test_real_sqlite(self):
        _sqlite()

    def test_real_loopback(self):
        _loopback()

    def test_permission_failure(self):
        def denied():
            raise PermissionError('denied')
        self.assertEqual(_probe('socket', denied), {'name': 'socket', 'status': 'failed', 'error': 'PermissionError'})

    def test_partial_failure(self):
        with patch('omega_platform_check._loopback', side_effect=OSError('unavailable')):
            report = readiness()
        self.assertFalse(report['core_probes_passed'])
        self.assertFalse(report['full_application_verified'])
        self.assertFalse(report['rust_cli_execution_verified'])

    def test_success_report(self):
        with patch('omega_platform_check._loopback'), patch('omega_platform_check._sqlite'):
            report = readiness()
        self.assertTrue(report['core_probes_passed'])
        self.assertEqual(len(report['checks']), 2)
        self.assertFalse(report['full_application_verified'])

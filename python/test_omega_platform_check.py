import unittest
from unittest.mock import patch
from omega_platform_check import readiness, _probe, _sqlite, _loopback, _sqlite_uri


class PlatformCheckTests(unittest.TestCase):
    def test_real_sqlite(self):
        _sqlite()

    def test_real_sqlite_uri(self):
        _sqlite_uri()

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
        with patch('omega_platform_check._loopback'), patch('omega_platform_check._sqlite'), patch('omega_platform_check._sqlite_uri'):
            report = readiness()
        self.assertTrue(report['core_probes_passed'])
        self.assertEqual(len(report['checks']), 3)
        self.assertFalse(report['full_application_verified'])

    def test_uri_failure(self):
        with patch('omega_platform_check._sqlite_uri', side_effect=OSError('unavailable')):
            report = readiness()
        self.assertFalse(report['core_probes_passed'])
        self.assertEqual(report['checks'][-1]['status'], 'failed')

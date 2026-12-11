"""Portable CLI adapter checks; mocks do not emulate actual OS execution."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import omega_bridge
import omega_matrix


class CrossPlatformTests(unittest.TestCase):
    def test_binary_names(self):
        self.assertEqual(omega_bridge.native_executable_name('nt'), 'cyberforge-omega.exe')
        self.assertEqual(omega_bridge.native_executable_name('posix'), 'cyberforge-omega')

    def test_fixed_path(self):
        path = omega_bridge.native_path()
        self.assertTrue(path.is_absolute())
        self.assertEqual(path.parent.name, 'release')
        self.assertEqual(path.parent.parent.name, 'target')
        self.assertEqual(omega_matrix.native_path(), path)

    def test_stats_utf8_protocol(self):
        payload = dict(count=2, mean=2., variance=1., min=1., max=3.)
        with patch('omega_bridge.subprocess.run', return_value=Mock(stdout=json.dumps(payload))) as run:
            self.assertEqual(omega_bridge.summarize([1,3]), payload)
            args, kwargs = run.call_args
            self.assertEqual(args[0][1:], ['stats','1.0','3.0'])
            self.assertEqual(args[0][0], str(omega_bridge.native_path()))
            self.assertEqual(kwargs['encoding'], 'utf-8')
            self.assertEqual(kwargs['timeout'], 10)
            self.assertTrue(kwargs['check'])
            self.assertFalse(kwargs.get('shell',False))

    def test_matrix_utf8_protocol(self):
        payload = dict(rows=1, cols=1, values=[6.])
        path = Path('folder with spaces') / omega_bridge.native_executable_name()
        with patch('omega_bridge.subprocess.run', return_value=Mock(stdout=json.dumps(payload))) as run:
            self.assertEqual(omega_bridge.matmul([[2]],[[3]],executable=path),[[6.]])
            args, kwargs = run.call_args
            self.assertEqual(args[0], [str(path.resolve()),'matmul','1','1','1','2.0','3.0'])
            self.assertEqual(kwargs['encoding'], 'utf-8')
            self.assertFalse(kwargs.get('shell',False))

    def test_invalid_response_rejected(self):
        with patch('omega_bridge.subprocess.run', return_value=Mock(stdout='{}')):
            with self.assertRaises(ValueError):
                omega_bridge.summarize([1])
            with self.assertRaises(ValueError):
                omega_bridge.matmul([[1]],[[1]])

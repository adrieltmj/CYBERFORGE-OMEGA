import unittest
from types import SimpleNamespace
from unittest.mock import patch
from omega_hpc import hpc_matmul
from omega_hpc_policy import select_cpu_backend


class PolicyTests(unittest.TestCase):
    def test_threshold(self):
        self.assertEqual(select_cpu_backend(1, 1, 1, True, True), 'python')
        self.assertEqual(select_cpu_backend(16, 16, 16, True, True), 'numpy')
        self.assertEqual(select_cpu_backend(16, 16, 16, False, True), 'rust-native')
        self.assertEqual(select_cpu_backend(16, 16, 16, False, False), 'python')

    def test_small_does_not_probe(self):
        with patch('omega_hpc._numpy') as np, patch('omega_hpc.native_module') as native:
            self.assertEqual(hpc_matmul([[2]], [[3]], 'auto')['values'], [[6]])
            np.assert_not_called()
            native.assert_not_called()

    def test_python_fallback(self):
        a = [[1]*16 for _ in range(16)]
        with patch('omega_hpc._numpy', return_value=None), patch('omega_hpc.native_module', return_value=None):
            self.assertEqual(hpc_matmul(a, a, 'auto'), hpc_matmul(a, a))

    def test_native_route(self):
        a = [[1]*16 for _ in range(16)]
        result = [[16]*16 for _ in range(16)]
        with patch('omega_hpc._numpy', return_value=None), patch('omega_hpc.native_module', return_value=SimpleNamespace()), patch('omega_hpc.native_matmul', return_value=result):
            self.assertEqual(hpc_matmul(a, a, 'auto')['backend'], 'rust-native')

    def test_numpy_route(self):
        import omega_hpc
        if omega_hpc._numpy() is None:
            self.skipTest('optional NumPy unavailable')
        a = [[1]*16 for _ in range(16)]
        with patch('omega_hpc.native_module') as native:
            result = hpc_matmul(a, a, 'auto')
            self.assertEqual(result['backend'], 'numpy')
            self.assertEqual(result['values'], hpc_matmul(a, a)['values'])
            native.assert_not_called()

    def test_backend_failure_not_hidden(self):
        a = [[1]*16 for _ in range(16)]
        with patch('omega_hpc._numpy', return_value=None), patch('omega_hpc.native_module', return_value=SimpleNamespace()), patch('omega_hpc.native_matmul', side_effect=ValueError('native failed')):
            with self.assertRaisesRegex(ValueError, 'native failed'):
                hpc_matmul(a, a, 'auto')

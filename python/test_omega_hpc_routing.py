import unittest
from types import SimpleNamespace
from unittest.mock import patch
from omega_hpc import hpc_matmul, compare_cpu


class NativeRoutingTests(unittest.TestCase):
    def test_explicit_routing(self):
        with patch('omega_hpc_native.native_module', return_value=SimpleNamespace(matmul=lambda a,b:[[11.0]])):
            self.assertEqual(hpc_matmul([[1,2]],[[3],[4]],'rust-native'),
                             {'backend':'rust-native','dtype':'float64','values':[[11.0]]})

    def test_no_silent_fallback(self):
        with patch('omega_hpc_native.native_module',return_value=None):
            with self.assertRaises(ValueError):
                hpc_matmul([[1]],[[2]],'rust-native')

    def test_benchmark_unavailable(self):
        with patch('omega_hpc.native_module',return_value=None):
            row = compare_cpu(2,1)['cases'][-1]
            self.assertEqual(row,{'backend':'rust-native','status':'unavailable'})

    def test_benchmark_native_reference(self):
        def reference(a,b):
            return hpc_matmul(a,b)['values']
        with patch('omega_hpc.native_module',return_value=SimpleNamespace(matmul=reference)), patch('omega_hpc_native.native_module',return_value=SimpleNamespace(matmul=reference)):
            row = compare_cpu(4,2)['cases'][-1]
            self.assertEqual(row['backend'],'rust-native')
            self.assertTrue(row['passed'])
            self.assertEqual(row['max_abs_error'],0)

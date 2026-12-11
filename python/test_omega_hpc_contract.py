import unittest
from unittest.mock import patch
from omega_hpc import hpc_matmul, preview_matmul
from omega_hpc_contract import matrix_workload


class HPCContractTests(unittest.TestCase):
    def test_rectangular_payload(self):
        r = matrix_workload(3, 5, 7)
        self.assertEqual(r['scalar_products'], 105)
        self.assertEqual(r['left_payload_bytes'], 120)
        self.assertEqual(r['right_payload_bytes'], 280)
        self.assertEqual(r['result_payload_bytes'], 168)
        self.assertEqual(r['logical_payload_bytes'], 568)
        self.assertFalse(r['gpu_opt_in'])
        self.assertEqual(matrix_workload(64, 64, 64)['logical_payload_bytes'], 98304)

    def test_strict_dimensions_and_backend(self):
        for args in ((0, 1, 1), (65, 1, 1), (True, 1, 1), (1.0, 1, 1),
                     (1, 1, 1, []), (1, 1, 1, 'unknown')):
            with self.subTest(args=args), self.assertRaises(ValueError):
                matrix_workload(*args)

    def test_explicit_gpu_preview_does_not_probe(self):
        with patch('omega_hpc._numpy') as numpy, patch('omega_hpc.native_module') as native, \
                patch('omega_hpc.tensor_matmul') as tensor:
            r = preview_matmul(64, 64, 64, 'cuda')
            self.assertEqual(r['selected_backend'], 'cuda')
            self.assertTrue(r['gpu_opt_in'])
            self.assertEqual(r['availability'], 'not_checked')
            self.assertFalse(r['calculation_executed'])
            self.assertFalse(r['hardware_verified'])
            numpy.assert_not_called()
            native.assert_not_called()
            tensor.assert_not_called()

    def test_small_preview_avoids_optional_packages(self):
        with patch('omega_hpc._numpy') as numpy, patch('omega_hpc.native_module') as native:
            r = preview_matmul(1, 1, 1)
            self.assertEqual(r['selection_reason'], 'small_workload')
            self.assertEqual(r['selected_backend'], 'python')
            numpy.assert_not_called()
            native.assert_not_called()

    def test_auto_preview_cpu_only(self):
        for np, native, selected in ((object(), object(), 'numpy'),
                                     (None, object(), 'rust-native'),
                                     (None, None, 'python')):
            with patch('omega_hpc._numpy', return_value=np), \
                    patch('omega_hpc.native_module', return_value=native), \
                    patch('omega_hpc.tensor_matmul') as tensor:
                r = preview_matmul(16, 16, 16)
                self.assertEqual(r['selected_backend'], selected)
                self.assertFalse(r['gpu_opt_in'])
                tensor.assert_not_called()

    def test_execution_uses_same_selection(self):
        a = [[1] * 16 for _ in range(16)]
        with patch('omega_hpc._numpy', return_value=None), \
                patch('omega_hpc.native_module', return_value=None):
            r = preview_matmul(16, 16, 16)
            actual = hpc_matmul(a, a, 'auto')
            self.assertEqual(actual['backend'], r['selected_backend'])
            self.assertEqual(actual['values'], [[16] * 16 for _ in range(16)])
            self.assertEqual(set(actual), {'backend', 'dtype', 'values'})

    def test_invalid_preview_before_probe(self):
        with patch('omega_hpc._numpy') as numpy, patch('omega_hpc.native_module') as native:
            with self.assertRaises(ValueError):
                preview_matmul(65, 64, 64)
            numpy.assert_not_called()
            native.assert_not_called()

import unittest
from omega_math_contract import residual_vector, linear_residual_diagnostics
from omega_numerics import linear_system
from omega_qr import least_squares


class MathContractTests(unittest.TestCase):
    def test_rectangular_residual_and_no_mutation(self):
        a, b, x = [[1, 2], [3, 4], [5, 6]], [7, 17, 29], [2, 3]
        self.assertEqual(residual_vector(a, b, x), [1, 1, -1])
        self.assertEqual(a, [[1, 2], [3, 4], [5, 6]])
        self.assertEqual(b, [7, 17, 29])
        self.assertEqual(x, [2, 3])

    def test_cancellation(self):
        self.assertEqual(residual_vector([[1e16, 1, -1e16]], [0], [1, 1, 1]), [1])

    def test_normwise_reference_and_zero_scale(self):
        result = linear_residual_diagnostics([[2, 0], [0, 3]], [3, 7], [2, 2])
        self.assertEqual(result, {'residual_inf': 1.0, 'backward_error': 1/13})
        self.assertEqual(linear_residual_diagnostics([[0]], [0], [0]),
                         {'residual_inf': 0.0, 'backward_error': 0.0})

    def test_shape_type_and_nonfinite_rejected(self):
        for a, b, x in (([], [], []), ([[1]], [], [1]),
                        ([[1, 2]], [1], [1]), ([[True]], [1], [1]),
                        ([[1]], [float('nan')], [1]), ([[1]], [1], [float('inf')]),
                        ([[1]] * 129, [1] * 129, [1]),
                        ([[1] * 33], [1], [1] * 33)):
            with self.subTest(a=a), self.assertRaises(ValueError):
                residual_vector(a, b, x)

    def test_nonfinite_product_or_scale_rejected(self):
        with self.assertRaises(ValueError):
            residual_vector([[1e308]], [0], [2])
        with self.assertRaises(ValueError):
            linear_residual_diagnostics([[1e308]], [1e308], [1])

    def test_linear_solver_legacy_output(self):
        result = linear_system([[2, 0], [0, 3]], [4, 9])
        self.assertEqual(result, {'solution':[2, 3], 'residual_inf':0, 'backward_error':0})

    def test_qr_legacy_output_and_inconsistent_data(self):
        result = least_squares([[1], [1], [1]], [1, 2, 3])
        self.assertEqual(set(result), {'solution','residual_l2','rows','columns','method'})
        self.assertAlmostEqual(result['solution'][0], 2)
        self.assertAlmostEqual(result['residual_l2'], 2**0.5)
        self.assertEqual(result['method'], 'householder_qr')

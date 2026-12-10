import copy
import math
import unittest
from omega_qr import least_squares


class QRTests(unittest.TestCase):
    def test_exact_line(self):
        result = least_squares([[1, 0], [1, 1], [1, 2], [1, 3]], [2, 5, 8, 11])
        for actual, want in zip(result['solution'], [2, 3]):
            self.assertAlmostEqual(actual, want, places=12)
        self.assertLess(result['residual_l2'], 1e-12)

    def test_noisy_line(self):
        result = least_squares([[1, 0], [1, 1], [1, 2]], [1, 4, 3])
        self.assertAlmostEqual(result['solution'][0], 5/3)
        self.assertAlmostEqual(result['solution'][1], 1)
        self.assertAlmostEqual(result['residual_l2'], math.sqrt(8/3))

    def test_square(self):
        result = least_squares([[0, 2], [3, 4]], [4, 11])
        self.assertAlmostEqual(result['solution'][0], 1)
        self.assertAlmostEqual(result['solution'][1], 2)

    def test_single_column(self):
        self.assertAlmostEqual(least_squares([[2], [2]], [2, 6])['solution'][0], 2)

    def test_scale(self):
        for scale in [1e-100, 1e5]:
            result = least_squares([[scale, 0], [0, scale]], [2*scale, 3*scale])
            self.assertAlmostEqual(result['solution'][0], 2)
            self.assertAlmostEqual(result['solution'][1], 3)

    def test_rank_rejection(self):
        for a in [[[0], [0]], [[1e-300], [1e-300]], [[1, 2], [2, 4]], [[1, 1], [1, 1+1e-15]]]:
            with self.assertRaises(ValueError):
                least_squares(a, [1, 2])

    def test_invalid(self):
        for a, b in [([], []), ([[1, 2]], [1]), ([[1], [1, 2]], [1, 2]),
                     ([[True]], [1]), ([[1]], [float('nan')]),
                     ([[float('inf')]], [1]), ([[1]], []), ([[1]]*129, [1]*129)]:
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                least_squares(a, b)

    def test_immutable(self):
        a, b = [[1, 2], [3, 4]], [5, 6]
        original = copy.deepcopy((a, b))
        least_squares(a, b)
        self.assertEqual((a, b), original)


if __name__ == '__main__':
    unittest.main()

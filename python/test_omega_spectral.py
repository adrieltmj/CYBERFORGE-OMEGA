import copy
import unittest
from omega_spectral import symmetric_eigen


class SpectralTests(unittest.TestCase):
    def check(self, a, expected):
        original = copy.deepcopy(a)
        result = symmetric_eigen(a)
        self.assertEqual(a, original)
        self.assertEqual(len(result['eigenvalues']), len(expected))
        for got, want in zip(result['eigenvalues'], expected):
            self.assertAlmostEqual(got, want, delta=1e-11*max(abs(want), 1e-200))
        self.assertLess(result['scaled_residual_max'], 1e-12)
        self.assertLess(result['orthogonality_error_max'], 1e-12)

    def test_diagonal(self):
        self.check([[4,0,0],[0,-2,0],[0,0,1]], [-2,1,4])

    def test_rotated(self):
        self.check([[2,1],[1,2]], [1,3])

    def test_negative_off_diagonal(self):
        self.check([[2,-1],[-1,2]], [1,3])

    def test_repeated(self):
        self.check([[2,0,0],[0,2,0],[0,0,2]], [2,2,2])

    def test_zero(self):
        self.check([[0,0],[0,0]], [0,0])

    def test_small_scale(self):
        self.check([[2e-100,1e-100],[1e-100,2e-100]], [1e-100,3e-100])

    def test_single(self):
        self.check([[-3]], [-3])

    def test_invalid(self):
        for a in [[], [[1,2]], [[1,2],[3,4]], [[True]], [[float('nan')]], [[float('inf')]], [[0]*17 for _ in range(17)]]:
            with self.subTest(a=a), self.assertRaises(ValueError):
                symmetric_eigen(a)


if __name__ == '__main__':
    unittest.main()

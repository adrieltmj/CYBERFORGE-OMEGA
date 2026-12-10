import copy
import unittest
from omega_svd import compact_svd


class SVDTests(unittest.TestCase):
    def check(self, matrix, expected):
        original = copy.deepcopy(matrix)
        result = compact_svd(matrix)
        self.assertEqual(matrix, original)
        self.assertEqual(result['rank'], len(expected))
        self.assertEqual(len(result['u']), len(matrix))
        self.assertTrue(all(len(row)==len(expected) for row in result['u']))
        self.assertEqual(len(result['vt']), len(expected))
        self.assertTrue(all(len(row)==len(matrix[0]) for row in result['vt']))
        for actual, want in zip(result['singular_values'], expected):
            self.assertAlmostEqual(actual, want, delta=1e-11*abs(want))
        self.assertLess(result['scaled_residual_max'], 1e-11)
        self.assertLess(result['orthogonality_error_max'], 1e-11)

    def test_diagonal(self):
        self.check([[3,0],[0,-2]], [3,2])

    def test_tall(self):
        self.check([[1,0],[0,2],[0,0]], [2,1])

    def test_wide(self):
        self.check([[1,0,0],[0,2,0]], [2,1])

    def test_rank_one(self):
        self.check([[1,2],[2,4]], [5])

    def test_zero(self):
        self.check([[0,0,0],[0,0,0]], [])

    def test_rotated(self):
        self.check([[2,1],[1,2]], [3,1])

    def test_small_scale(self):
        self.check([[2e-100,0],[0,1e-100]], [2e-100,1e-100])

    def test_invalid(self):
        for matrix in ([], [[1],[1,2]], [[True]], [[float('nan')]], [[float('inf')]], [[1e-300]], [[0]*17]):
            with self.subTest(matrix=matrix), self.assertRaises(ValueError):
                compact_svd(matrix)


if __name__ == '__main__':
    unittest.main()

import math
import statistics
import unittest
import omega_native as native


class NativeTests(unittest.TestCase):
    def test_statistics(self):
        x = list(range(1000))
        result = native.summarize(x)
        self.assertEqual(result["count"], len(x))
        self.assertAlmostEqual(result["mean"], statistics.mean(x))
        self.assertAlmostEqual(result["variance"], statistics.pvariance(x))

    def test_dot_cancellation(self):
        self.assertEqual(native.dot([1e16, 1., -1e16], [1., 1., 1.]), 1.)

    def test_integral(self):
        self.assertEqual(native.trapezoid([0., 1., 2.], 1.), 2.)

    def test_matrix(self):
        self.assertEqual(native.matmul([[1, 2, 3], [4, 5, 6]], [[7, 8], [9, 10], [11, 12]]),
                         [[58, 64], [139, 154]])

    def test_lane_matrix(self):
        a = [[1,2,3,4,5], [6,7,8,9,10]]
        b = [[1,2], [3,4], [5,6], [7,8], [9,10]]
        self.assertEqual(native.matmul_lanes(a,b), native.matmul(a,b))
        self.assertEqual(native.matmul_lanes([[1e16,1,-1e16,0,0]], [[1]]*5), [[1]])

    def test_solve(self):
        for a, b in zip(native.solve([[3., 2.], [1., 2.]], [14., 10.]), [2., 4.]):
            self.assertAlmostEqual(a, b)

    def test_fft(self):
        for re, im in native.fft_real([1., 0., 0., 0.]):
            self.assertAlmostEqual(re, 1.)
            self.assertAlmostEqual(im, 0.)

    def test_nonfinite(self):
        with self.assertRaises(ValueError):
            native.summarize([math.inf])

    def test_oversized(self):
        with self.assertRaises(ValueError):
            native.summarize([1.] * 100001)

    def test_ragged(self):
        with self.assertRaises(ValueError):
            native.matmul([[1], [2, 3]], [[1]])

    def test_singular(self):
        with self.assertRaises(ValueError):
            native.solve([[1., 2.], [2., 4.]], [3., 6.])


if __name__ == "__main__":
    unittest.main()

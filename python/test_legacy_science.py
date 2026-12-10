import math
import unittest
from legacy_science import (
    bootstrap_mean, describe, integrate_polynomial, monte_carlo_pi,
    numbers, regression, solve_linear, spectrum,
)

class LegacyScienceTests(unittest.TestCase):
    def test_description(self):
        self.assertEqual(describe([1, 2, 3])["mean"], 2)
    def test_regression(self):
        self.assertAlmostEqual(regression([1, 2, 3], [3, 5, 7])["slope"], 2)
    def test_pi_reproducibility(self):
        self.assertEqual(monte_carlo_pi(1000, 42), monte_carlo_pi(1000, 42))
    def test_integral(self):
        self.assertAlmostEqual(integrate_polynomial([0, 1], 0, 2), 2)
    def test_linear(self):
        for actual, expected in zip(solve_linear([[3, 2], [1, 2]], [14, 10]), [2, 4]):
            self.assertAlmostEqual(actual, expected)
    def test_singular(self):
        with self.assertRaises(ValueError):
            solve_linear([[1, 2], [2, 4]], [3, 6])
    def test_bootstrap(self):
        self.assertEqual(bootstrap_mean([4, 4, 4])["interval_95"], [4, 4])
    def test_bootstrap_budget(self):
        with self.assertRaises(ValueError):
            bootstrap_mean([1]*2000, 10000)
    def test_spectrum(self):
        bins = spectrum([math.sin(2*math.pi*i/16) for i in range(16)])["bins"]
        self.assertAlmostEqual(bins[1]["amplitude"], 1)
    def test_nonfinite(self):
        with self.assertRaises(ValueError):
            numbers([float("nan")])

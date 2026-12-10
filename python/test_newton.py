import math
import unittest
from newton import exact_evaluate, differentiate, antiderivative, bisect_root, minimize_unimodal


class NewtonTests(unittest.TestCase):
    def test_fraction(self):
        self.assertEqual(exact_evaluate(["1/3", "2/3"], "1/2"), "2/3")

    def test_decimal(self):
        self.assertEqual(exact_evaluate(["0.1", "0.2"], 1), "3/10")

    def test_large_integer(self):
        self.assertEqual(exact_evaluate([10**40, 1], 2), str(10**40 + 2))

    def test_derivative(self):
        self.assertEqual(differentiate([1, "2/3", 3]), ["2/3", "6"])

    def test_constant(self):
        self.assertEqual(differentiate([7, 0]), ["0"])

    def test_antiderivative(self):
        self.assertEqual(antiderivative([1, 2, 3]), ["0", "1", "1", "1"])

    def test_invalid_coefficients(self):
        for c in ([], [1]*34, [True], ["1/0"], ["1e8"], [1.0]):
            with self.subTest(c=c), self.assertRaises(ValueError):
                exact_evaluate(c, 1)

    def test_root(self):
        result = bisect_root([-2, 0, 1], 0, 2)
        self.assertTrue(result["converged"])
        self.assertAlmostEqual(result["root"], math.sqrt(2), places=8)

    def test_endpoint(self):
        self.assertEqual(bisect_root([-2, 1], 2, 4)["iterations"], 0)

    def test_bracket(self):
        with self.assertRaises(ValueError):
            bisect_root([1, 0, 1], -1, 1)

    def test_nonconvergence(self):
        self.assertFalse(bisect_root([-2, 0, 1], 0, 2, max_steps=1)["converged"])

    def test_minimum(self):
        result = minimize_unimodal([9, -6, 1], 0, 5)
        self.assertTrue(result["converged"])
        self.assertAlmostEqual(result["x"], 3, places=6)
        self.assertAlmostEqual(result["value"], 0, places=10)

    def test_boundary_minimum(self):
        self.assertEqual(minimize_unimodal([0, 1], 0, 5)["x"], 0)

    def test_invalid_parameters(self):
        for args in [(1, 0, 1e-9, 128), (0, math.inf, 1e-9, 128), (0, 1, 0, 128), (0, 1, 1e-9, 257)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                bisect_root([-1, 1], *args)

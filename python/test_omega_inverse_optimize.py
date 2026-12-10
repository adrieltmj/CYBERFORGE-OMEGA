import copy
import unittest
from omega_inverse import matrix_diagnostics, pseudo_inverse
from omega_optimize import quadratic_minimize


class InverseOptimizeTests(unittest.TestCase):
    def test_inverse(self):
        self.assertEqual(pseudo_inverse([[2,0],[0,4]])['values'], [[.5,0],[0,.25]])

    def test_rank_deficient(self):
        d = pseudo_inverse([[1,2],[2,4]])
        self.assertEqual(d['rank'],1)
        for row, expected in zip(d['values'], [[.04,.08],[.08,.16]]):
            for got,want in zip(row,expected): self.assertAlmostEqual(got,want)

    def test_wide_and_zero(self):
        self.assertEqual(pseudo_inverse([[1,0,0]])['values'], [[1],[0],[0]])
        self.assertEqual(pseudo_inverse([[0,0]])['values'], [[0],[0]])

    def test_condition(self):
        self.assertEqual(matrix_diagnostics([[4,0],[0,2]])['condition_2'],2)
        self.assertIsNone(matrix_diagnostics([[1,2],[2,4]])['condition_2'])
        self.assertIsNone(matrix_diagnostics([[0]])['retained_condition_2'])

    def test_quadratic(self):
        a,b = [[4,1],[1,3]],[1,2]
        original = copy.deepcopy((a,b))
        d = quadratic_minimize(a,b)
        self.assertTrue(d['converged'])
        self.assertAlmostEqual(d['solution'][0],1/11)
        self.assertAlmostEqual(d['solution'][1],7/11)
        self.assertAlmostEqual(d['objective'],-15/22)
        self.assertEqual((a,b),original)

    def test_zero_rhs(self):
        d = quadratic_minimize([[2]],[0])
        self.assertEqual(d['solution'],[0])
        self.assertTrue(d['converged'])
        self.assertEqual(d['iterations'],0)

    def test_iteration_budget(self):
        d = quadratic_minimize([[4,1],[1,3]],[1,2],max_iterations=1)
        self.assertFalse(d['converged'])
        self.assertEqual(d['iterations'],1)

    def test_invalid(self):
        for a,b in (([[1,2],[2,1]],[1,2]),([[0]],[1]),([[1]],[True]),([[1]],[float('nan')]),([[1]],[])):
            with self.assertRaises(ValueError): quadratic_minimize(a,b)
        for kwargs in ({'tolerance':0},{'max_iterations':True},{'max_iterations':129}):
            with self.assertRaises(ValueError): quadratic_minimize([[1]],[1],**kwargs)

    def test_tiny_rhs(self):
        d=quadratic_minimize([[1]],[1e-200])
        self.assertTrue(d['converged'])
        self.assertEqual(d['solution'],[1e-200])

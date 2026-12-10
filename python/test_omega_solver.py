import math
import random
import unittest
from omega_solver import adaptive_integral, polynomial_minimize


class SolverTests(unittest.TestCase):
    def test_cubic_integral(self):
        r = adaptive_integral([1,2,3,4],0,1)
        self.assertAlmostEqual(r['integral'],4)
        self.assertTrue(r['converged'])

    def test_refinement(self):
        r = adaptive_integral([0,0,0,0,1],0,1,1e-9)
        self.assertTrue(r['converged'])
        self.assertLess(abs(r['integral']-.2),1e-9)
        self.assertGreater(r['panels'],4)

    def test_panel_limit(self):
        r = adaptive_integral([0,0,0,0,1],0,1,1e-12,4)
        self.assertFalse(r['converged'])
        self.assertEqual(r['reason'],'panel_limit')
        self.assertEqual(r['evaluations'],8)

    def test_seeded_cubics(self):
        rng = random.Random(77)
        for _ in range(50):
            a = [rng.uniform(-4,4) for _ in range(4)]
            lo,hi = sorted([rng.uniform(-2,2),rng.uniform(-2,2)])
            exact = math.fsum(c*(hi**(i+1)-lo**(i+1))/(i+1) for i,c in enumerate(a))
            self.assertAlmostEqual(adaptive_integral(a,lo,hi)['integral'],exact,places=10)

    def test_minimum(self):
        r = polynomial_minimize([1,-2,1],-2,2)
        self.assertTrue(r['converged'])
        self.assertAlmostEqual(r['x'],1,places=7)
        self.assertFalse(r['global_minimum_certified'])

    def test_endpoint(self):
        self.assertEqual(polynomial_minimize([0,1],-2,2)['x'],-2)

    def test_iteration_limit(self):
        self.assertFalse(polynomial_minimize([1,-2,1],-2,2,1e-12,1)['converged'])

    def test_invalid(self):
        for fn in (adaptive_integral,polynomial_minimize):
            for args in (([],0,1),([True],0,1),([float('nan')],0,1),([1],1,0),([1],-3,1),([1],0,1,0),([1],0,1,1e-8,True)):
                with self.assertRaises(ValueError): fn(*args)

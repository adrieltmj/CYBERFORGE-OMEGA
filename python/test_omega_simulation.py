import math
import random
import statistics
import unittest
from omega_simulation import logistic_growth, monte_carlo_integral


class SimulationTests(unittest.TestCase):
    def test_growth_reference(self):
        r = logistic_growth(.1, 1, .1, 100, 7)
        self.assertEqual(r['times'][-1], 10)
        self.assertLess(r['max_sampled_abs_error'], 1e-6)
        self.assertAlmostEqual(r['values'][-1], 1/(1+9*math.exp(-10)), places=7)
        self.assertTrue(all(a <= b for a,b in zip(r['values'],r['values'][1:])))

    def test_fixed_points(self):
        for initial,rate in ((0,1),(1,1),(.3,0)):
            self.assertEqual(logistic_growth(initial,rate)['values'], [initial]*11)

    def test_convergence(self):
        a = logistic_growth(.2,1,.2,20,20)['max_sampled_abs_error']
        b = logistic_growth(.2,1,.1,40,40)['max_sampled_abs_error']
        self.assertLess(b,a/10)

    def test_sample_budget(self):
        self.assertEqual(len(logistic_growth(.2,1,.1,127,1)['values']),128)
        with self.assertRaises(ValueError): logistic_growth(.2,1,.1,128,1)

    def test_invalid_growth(self):
        for args in ((True,),(-1,),(float('nan'),),(.1,-1),(.1,10,1),(.1,1,0),(.1,1,.1,True),(.1,1,.1,4097)):
            with self.assertRaises(ValueError): logistic_growth(*args)

    def test_constant(self):
        r = monte_carlo_integral([3], 100, 74)
        self.assertEqual((r['estimate'],r['standard_error'],r['reference']), (3,0,3))

    def test_seeded_reference(self):
        for seed in range(20):
            r = monte_carlo_integral([1,-2,3], 256, seed)
            rng = random.Random(seed)
            xs = [rng.random() for _ in range(256)]
            values = [1-2*x+3*x*x for x in xs]
            self.assertAlmostEqual(r['estimate'], statistics.mean(values), places=13)
            self.assertAlmostEqual(r['standard_error'], statistics.stdev(values)/16, places=13)
            self.assertEqual(r['reference'],1)
            self.assertEqual(r,monte_carlo_integral([1,-2,3],256,seed))

    def test_invalid_monte_carlo(self):
        for args in (([],),([True],),([float('inf')],),([1]*17,),([1],1),([1],16385),([1],2,-1),([1],2,True)):
            with self.assertRaises(ValueError): monte_carlo_integral(*args)

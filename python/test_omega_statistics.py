import math
import random
import statistics
import unittest
from omega_statistics import multivariate_stats, normal_probability, wilson_interval


class StatisticsTests(unittest.TestCase):
    def test_covariance_and_constant(self):
        r = multivariate_stats([[1,2,7],[2,4,7],[3,6,7]])
        self.assertEqual(r['means'], [2,4,7])
        self.assertEqual(r['covariance'], [[1,2,0],[2,4,0],[0,0,0]])
        self.assertAlmostEqual(r['correlation'][0][1], 1)
        self.assertIsNone(r['correlation'][2][2])
        self.assertIsNone(r['correlation'][0][2])

    def test_population(self):
        r = multivariate_stats([[1,-1],[3,-3]], False)
        self.assertEqual(r['covariance'], [[1,-1],[-1,1]])
        self.assertAlmostEqual(r['correlation'][0][1], -1)

    def test_reference(self):
        rng = random.Random(73)
        for _ in range(60):
            a = [[rng.uniform(-100,100) for _ in range(3)] for _ in range(12)]
            r = multivariate_stats(a)
            cols = list(zip(*a))
            for i in range(3):
                for j in range(3):
                    self.assertAlmostEqual(r['covariance'][i][j], statistics.covariance(cols[i],cols[j]), places=9)
                    self.assertAlmostEqual(r['correlation'][i][j], statistics.correlation(cols[i],cols[j]), places=12)

    def test_small_scales(self):
        r = multivariate_stats([[0,0],[1e-200,2e-200],[2e-200,4e-200]])
        self.assertAlmostEqual(r['correlation'][0][1], 1)
        self.assertEqual(r['covariance'][0][0], 0)
        r = multivariate_stats([[999999,1],[999999+1e-9,2],[999999+2e-9,3]])
        self.assertGreater(r['correlation'][0][1], .99)

    def test_normal_reference(self):
        for x in (-8,-2,0,2,8):
            r = normal_probability(x)
            self.assertAlmostEqual(r['pdf'], statistics.NormalDist().pdf(x))
            self.assertAlmostEqual(r['cdf'], statistics.NormalDist().cdf(x))
            self.assertAlmostEqual(r['cdf']+r['survival'], 1)
        self.assertGreater(normal_probability(10)['survival'], 0)
        self.assertEqual(normal_probability(5,5,2)['cdf'], .5)

    def test_wilson(self):
        r = wilson_interval(50,100)
        self.assertAlmostEqual(r['lower'], .4038315303659956)
        self.assertAlmostEqual(r['upper'], .5961684696340044)
        self.assertEqual(wilson_interval(0,10)['lower'], 0)
        self.assertEqual(wilson_interval(10,10)['upper'], 1)
        self.assertLess(wilson_interval(50,100,.99)['lower'], r['lower'])

    def test_invalid(self):
        for rows in ([],[[1]],[[1],[1,2]],[[True],[1]],[[float('nan')],[1]],[[1]*17]*2):
            with self.assertRaises(ValueError): multivariate_stats(rows)
        with self.assertRaises(ValueError): multivariate_stats([[1],[2]],1)
        for s in (0,-1,1e-20,float('inf'),True):
            with self.assertRaises(ValueError): normal_probability(0,0,s)
        for args in ((1,0),(3,2),(True,2),(1,2,1),(1,2,float('nan'))):
            with self.assertRaises(ValueError): wilson_interval(*args)

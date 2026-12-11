import copy
import math
import unittest
from omega_probability import (binomial_probability, poisson_probability,
                               normal_mean_interval)
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report


class ProbabilityTests(unittest.TestCase):
    def test_binomial_reference(self):
        r = binomial_probability(10, 5, .5)
        self.assertAlmostEqual(r['pmf'], 252/1024)
        self.assertAlmostEqual(r['cdf'], 638/1024)
        self.assertAlmostEqual(r['survival'], 386/1024)
        self.assertEqual(r['variance'], 2.5)

    def test_binomial_boundaries_and_rare_tail(self):
        self.assertEqual(binomial_probability(0, 0, .3)['pmf'], 1)
        self.assertEqual(binomial_probability(10, 0, 0)['cdf'], 1)
        self.assertEqual(binomial_probability(10, 9, 1)['survival'], 1)
        r = binomial_probability(256, 0, 1e-20)
        self.assertAlmostEqual(r['survival']/2.56e-18, 1, places=12)
        self.assertEqual(r['cdf'], 1)

    def test_poisson_reference_and_zero(self):
        r = poisson_probability(2, 0)
        self.assertAlmostEqual(r['pmf'], math.exp(-2))
        self.assertAlmostEqual(r['cdf'], math.exp(-2))
        self.assertAlmostEqual(r['survival'], -math.expm1(-2))
        self.assertEqual(poisson_probability(0, 10)['cdf'], 1)
        self.assertEqual(poisson_probability(0, 0)['pmf'], 1)

    def test_poisson_independent_tails(self):
        for rate, k in ((1e-20, 0), (100, 100), (100, 512), (1, 20)):
            r = poisson_probability(rate, k)
            self.assertAlmostEqual(r['cdf']+r['survival'], 1, places=11)
            self.assertGreater(r['survival'], 0)
        self.assertAlmostEqual(poisson_probability(1e-20, 0)['survival']/1e-20, 1)

    def test_mean_interval_and_ownership(self):
        values = [8, 10, 12, 10]
        original = copy.deepcopy(values)
        r = normal_mean_interval(values, 2)
        self.assertEqual(r['mean'], 10)
        self.assertEqual(r['standard_error'], 1)
        self.assertAlmostEqual(r['lower'], 8.040036015459947)
        self.assertAlmostEqual(r['upper'], 11.959963984540053)
        self.assertEqual(values, original)

    def test_invalid_inputs(self):
        for fn, args in (
            (binomial_probability, (True, 0, .5)),
            (binomial_probability, (257, 0, .5)),
            (binomial_probability, (5, 6, .5)),
            (binomial_probability, (5, 1, float('nan'))),
            (poisson_probability, (101, 0)),
            (poisson_probability, (1, 513)),
            (poisson_probability, (-1, 0)),
            (normal_mean_interval, ([], 1)),
            (normal_mean_interval, ([True], 1)),
            (normal_mean_interval, ([1], 0)),
            (normal_mean_interval, ([1], 1, 1)),
        ):
            with self.subTest(fn=fn.__name__, args=args), self.assertRaises(ValueError):
                fn(*args)

    def test_catalogue_integration(self):
        names = {'binomial_probability', 'poisson_probability', 'normal_mean_interval'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations']
                    if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples}, names)
        for example in examples:
            with self.subTest(operation=example['operation']):
                report = run_plan([example], budget=CREDITS[example['operation']])
                self.assertTrue(verify_report(report))
                result = report['report']['results'][0]
                self.assertEqual(result['status'], 'ok')
                self.assertEqual(result['module'], 'NEWTON')

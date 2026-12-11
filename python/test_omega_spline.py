import copy
import unittest
from omega_spline import natural_cubic_spline
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report


class NaturalSplineTests(unittest.TestCase):
    def test_linear_nonuniform(self):
        result = natural_cubic_spline([0,1,3], [1,3,7], [3,.5,0,2])
        self.assertEqual(result['predictions'], [7,2,1,5])
        self.assertEqual(result['derivatives'], [2]*4)
        self.assertEqual(result['knot_second_derivatives'], [0]*3)
        self.assertEqual(result['integral'], 12)

    def test_curved_reference(self):
        result = natural_cubic_spline([0,1,2], [0,1,0], [0,.5,1,1.5,2])
        self.assertEqual(result['predictions'], [0,.6875,1,.6875,0])
        self.assertEqual(result['knot_second_derivatives'], [0,-3,0])
        self.assertEqual(result['derivatives'], [1.5,1.125,0,-1.125,-1.5])
        self.assertEqual(result['integral'], 1.25)

    def test_two_knots(self):
        r = natural_cubic_spline([-1,1], [-3,3], [0])
        self.assertEqual(r['predictions'], [0])
        self.assertEqual(r['derivatives'], [3])
        self.assertEqual(r['integral'], 0)

    def test_invalid(self):
        for args in (([0,0],[1,2],[0]), ([1,0],[1,2],[0]),
                     ([0,1e-12,1],[0,1,2],[0]), ([0,1],[1],[0]),
                     ([0,1],[0,1],[2]), ([0,1],[0,True],[0]),
                     ([0,1],[0,float('nan')],[0]), ([0,1],[0,1],[0]*257)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                natural_cubic_spline(*args)

    def test_continuity_and_ownership(self):
        args = ([0,1,2,4], [0,2,-1,3], [1-1e-8,1,1+1e-8])
        original = copy.deepcopy(args)
        r = natural_cubic_spline(*args)
        self.assertAlmostEqual(r['derivatives'][0], r['derivatives'][2], places=6)
        self.assertEqual(r['predictions'][1], 2)
        self.assertEqual(args, original)

    def test_catalogue_integration(self):
        example = next(o['example'] for m in catalog()['modules']
                       for o in m['operations'] if o['name']=='natural_cubic_spline')
        self.assertEqual(CREDITS['natural_cubic_spline'], 8)
        report = run_plan([example], budget=8)
        self.assertTrue(verify_report(report))
        record = report['report']['results'][0]
        self.assertEqual(record['module'], 'NEWTON')
        self.assertEqual(record['status'], 'ok')
        self.assertEqual(record['result']['integral'], 1.25)

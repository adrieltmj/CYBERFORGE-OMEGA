import math
import unittest
from omega_ode import affine_ode
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report


class AdaptiveODETests(unittest.TestCase):
    def test_constant_derivative_exact(self):
        r = affine_ode(2,0,3,2)
        self.assertTrue(r['reached_end'])
        self.assertEqual(r['time'],2)
        self.assertAlmostEqual(r['value'],8,places=13)
        self.assertEqual(r['reference'],8)
        self.assertEqual(r['attempts'],r['accepted_steps']+r['rejected_steps'])
        self.assertEqual(r['rhs_evaluations'],12*r['attempts'])

    def test_exponential_decay_and_growth(self):
        for rate in (-2,2):
            r = affine_ode(1,rate,0,2,1e-11,1e-11)
            self.assertTrue(r['reached_end'])
            self.assertLess(abs(r['value']-math.exp(2*rate)),1e-6)
            self.assertLessEqual(r['max_accepted_normalized_error'],1)
            self.assertFalse(r['global_error_certified'])

    def test_forced_solution_and_equilibrium(self):
        r = affine_ode(0,-1,3,2)
        self.assertTrue(r['reached_end'])
        self.assertAlmostEqual(r['value'],3*(1-math.exp(-2)),places=6)
        r = affine_ode(3,-1,3,2)
        self.assertEqual(r['value'],3)
        self.assertAlmostEqual(r['reference_abs_error'],0,places=13)

    def test_rejection_and_attempt_limit(self):
        r = affine_ode(1,2,0,2,1e-12,1e-12,0.5,1)
        self.assertFalse(r['reached_end'])
        self.assertEqual(r['reason'],'attempt_limit')
        self.assertEqual(r['accepted_steps'],0)
        self.assertEqual(r['rejected_steps'],1)
        self.assertEqual(r['time'],0)
        self.assertEqual(r['value'],1)
        self.assertEqual(r['reference_abs_error'],0)
        self.assertIsNone(r['max_accepted_normalized_error'])

    def test_parameter_budgets(self):
        for kwargs in ({'initial':True},{'rate':3},{'forcing':float('nan')},
                       {'duration':0},{'duration':11},{'initial_step':1},
                       {'absolute_tolerance':0},{'relative_tolerance':1},
                       {'max_attempts':0},{'max_attempts':4097},{'max_attempts':True}):
            params = dict(initial=1,rate=-1,forcing=0,duration=1)
            params.update(kwargs)
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                affine_ode(**params)

    def test_catalogue_report(self):
        example = next(o['example'] for m in catalog()['modules'] for o in m['operations']
                       if o['name']=='affine_ode')
        result = run_plan([example])
        self.assertTrue(verify_report(result))
        record = result['report']['results'][0]
        self.assertEqual(record['module'],'NEWTON')
        self.assertEqual(record['status'],'ok')
        self.assertTrue(record['result']['reached_end'])

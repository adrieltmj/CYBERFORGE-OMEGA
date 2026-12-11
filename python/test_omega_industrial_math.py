import unittest
from fractions import Fraction
from omega_industrial_math import audit_industrial_math,_exact_poly,_matrix,_near,SCENARIOS
from omega_operations import OPERATIONS
from omega_workbench import run_plan,verify_report


class IndustrialMathTests(unittest.TestCase):
    def test_exact_reference(self):
        self.assertEqual(_exact_poly([1,2,3],Fraction(1,2)),Fraction(11,4))
        self.assertEqual(_exact_poly([1,2,3],Fraction(1,2),1),5)

    def test_comparison_rejects_wrong_results(self):
        for actual in (True,float('nan'),float('inf'),4):
            with self.assertRaises(ValueError):
                _near(actual,1)
        with self.assertRaises(ValueError):
            _matrix([[1,2]],[[1]])

    def test_complete_acceptance(self):
        r=audit_industrial_math(OPERATIONS,run_plan,verify_report)
        self.assertEqual(r['analytic_references']['reference_cases'],26)
        self.assertEqual(len(r['identity_scenarios']),len(SCENARIOS))
        self.assertTrue(r['passed'],r)
        self.assertFalse(r['industrial_certification'])

    def test_reject_failed_report(self):
        r=audit_industrial_math(OPERATIONS,lambda plan:{},lambda envelope:False)
        self.assertFalse(r['passed'])
        self.assertEqual(len(r['identity_scenarios']),10)
        self.assertTrue(all(not s['passed'] for s in r['identity_scenarios']))

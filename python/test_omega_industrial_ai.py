import unittest
from omega_industrial_ai import audit_industrial_ai,_probability,_state,_gradient,_near
from omega_operations import OPERATIONS
from omega_workbench import run_plan,verify_report
from omega_knowledge import restore_model


class IndustrialAITests(unittest.TestCase):
    def test_analytic_probability(self):
        self.assertEqual(_probability([-.125,0]),[.5,.5])
        self.assertEqual(restore_model(_state()).widths,(2,2))

    def test_gradient(self):
        _gradient(None)

    def test_reference_rejection(self):
        for value in (True,float('nan'),float('inf'),2):
            with self.assertRaises(ValueError):
                _near(value,1)

    def test_cpu_acceptance(self):
        result=audit_industrial_ai(OPERATIONS,run_plan,verify_report)
        self.assertEqual(result['reference_suite']['reference_cases'],19)
        self.assertEqual(len(result['scenarios']),9)
        self.assertTrue(result['passed'],result)
        self.assertFalse(result['gpu_verified'])
        self.assertFalse(result['generalization_certified'])

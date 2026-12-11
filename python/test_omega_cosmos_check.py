import unittest
from omega_cosmos_check import references, rejection_cases, audit_cosmos
from omega_operations import OPERATIONS
from omega_workbench import run_plan, verify_report


class CosmosAcceptanceTests(unittest.TestCase):
    def test_reference_inventory(self):
        expected = {n for n,(m,_) in OPERATIONS.items() if m=='COSMOS'}
        names = [n for n,_,_ in references()]
        self.assertEqual(set(names),expected)
        self.assertEqual(len(names),len(expected))
        self.assertEqual(len(rejection_cases()),8)

    def test_failed_integrity(self):
        r = audit_cosmos(OPERATIONS,lambda _: {},lambda _: False)
        self.assertFalse(r['passed'])
        self.assertEqual(r['passed_cases'],0)
        self.assertFalse(r['rk4_convergence']['passed'])

    def test_missing_inventory(self):
        r = audit_cosmos({},lambda _: {},lambda _: False)
        self.assertTrue(r['inventory_errors'])
        self.assertFalse(r['passed'])

    def test_cpu_acceptance(self):
        r = audit_cosmos(OPERATIONS,run_plan,verify_report)
        self.assertTrue(r['passed'],r)
        self.assertEqual(r['passed_cases'],24)
        self.assertTrue(all(c['passed'] for c in r['rejection_cases']))
        self.assertFalse(r['gpu_verified'])
        self.assertFalse(r['industrial_certification'])

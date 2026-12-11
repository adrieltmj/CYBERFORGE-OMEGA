import unittest
from omega_atlas_check import references,rejection_cases,audit_atlas
from omega_operations import OPERATIONS
from omega_workbench import run_plan,verify_report


class AtlasAcceptanceTests(unittest.TestCase):
    def test_inventory(self):
        names = [n for n,_,_ in references()]
        self.assertEqual(set(names),{n for n,(m,_) in OPERATIONS.items() if m=='ATLAS'})
        self.assertEqual(len(names),6)
        self.assertEqual(len(rejection_cases()),8)

    def test_failed_integrity(self):
        result = audit_atlas(OPERATIONS,lambda _: {},lambda _: False,storage=False)
        self.assertFalse(result['passed'])
        self.assertEqual(result['passed_cases'],0)
        self.assertFalse(result['storage_checked'])

    def test_failed_inventory(self):
        result = audit_atlas({},lambda _: {},lambda _: False,storage=False)
        self.assertTrue(result['inventory_errors'])
        self.assertFalse(result['passed'])

    def test_full_acceptance(self):
        result = audit_atlas(OPERATIONS,run_plan,verify_report)
        self.assertTrue(result['passed'],result)
        self.assertEqual(result['passed_cases'],6)
        self.assertEqual(len(result['rejection_cases']),8)
        self.assertEqual(len(result['scenarios']),4)
        self.assertFalse(result['remote_execution_verified'])
        self.assertFalse(result['industrial_certification'])

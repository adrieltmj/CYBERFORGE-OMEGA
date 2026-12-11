import unittest
from omega_athena_check import references,rejection_cases,audit_athena
from omega_operations import OPERATIONS
from omega_workbench import run_plan,verify_report


class AthenaAcceptanceTests(unittest.TestCase):
    def test_inventory(self):
        names = [name for name,_,_ in references()]
        self.assertEqual(set(names),{n for n,(m,_) in OPERATIONS.items() if m=='ATHENA'})
        self.assertEqual(len(names),14)
        self.assertEqual(len(rejection_cases()),8)

    def test_integrity_failure(self):
        result = audit_athena(OPERATIONS,lambda _: {},lambda _: False,storage=False)
        self.assertFalse(result['passed'])
        self.assertEqual(result['passed_cases'],0)
        self.assertFalse(result['storage_checked'])

    def test_inventory_failure(self):
        result = audit_athena({},lambda _: {},lambda _: False,storage=False)
        self.assertTrue(result['inventory_errors'])
        self.assertFalse(result['passed'])

    def test_acceptance(self):
        result = audit_athena(OPERATIONS,run_plan,verify_report)
        self.assertTrue(result['passed'],result)
        self.assertEqual(result['passed_cases'],14)
        self.assertEqual(len(result['scenarios']),3)
        self.assertTrue(result['storage_checked'])
        self.assertFalse(result['multiprocess_verified'])
        self.assertFalse(result['industrial_certification'])

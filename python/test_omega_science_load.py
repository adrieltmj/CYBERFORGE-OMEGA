import unittest
from omega_science_load import run_load
from omega_registry import ModelRegistry
from omega_operation_registry import build_registry
from omega_operations import OPERATIONS


class ScienceLoadTests(unittest.TestCase):
    def test_distinct_registry_contracts(self):
        self.assertTrue(callable(ModelRegistry))
        self.assertTrue(callable(build_registry))
        self.assertEqual(len(OPERATIONS), 47)

    def test_invalid_limits(self):
        for batches, workers in ((0, 1), (10, 1), (True, 1), (1, 0), (1, 5), (1, True)):
            with self.assertRaises(ValueError):
                run_load(batches, workers)

    def test_one_batch(self):
        result = run_load(1, 2)
        self.assertTrue(result['passed'])
        self.assertEqual(result['tasks'], 8)
        self.assertEqual(result['scientific_operations'], 16)
        self.assertEqual(result['saturation_checks'], 1)
        self.assertEqual(result['retained_reports_verified'], 8)
        self.assertFalse(result['industrial_certification'])

    def test_retention(self):
        result = run_load(9, 4)
        self.assertEqual(result['tasks'], 72)
        self.assertEqual(result['retained_reports_verified'], 64)
        self.assertEqual(result['database_audit']['finished_tasks'], 32)
        self.assertEqual(result['database_audit']['queued_tasks'], 0)

"""Integration coverage for NEWTON's bounded interpolation operation."""
import unittest
from omega_catalog import catalog
from omega_operations import OPERATIONS
from omega_resources import CREDITS, PlanBudgetError
from omega_workbench import run_plan, verify_report


class InterpolationIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.example = next(
            op['example'] for module in catalog()['modules']
            if module['id'] == 'NEWTON' for op in module['operations']
            if op['name'] == 'linear_interpolate'
        )

    def test_catalogue_and_budget(self):
        self.assertEqual(OPERATIONS['linear_interpolate'][0], 'NEWTON')
        self.assertEqual(CREDITS['linear_interpolate'], 3)
        with self.assertRaises(PlanBudgetError):
            run_plan([self.example], budget=2)
        report = run_plan([self.example], budget=3)
        self.assertTrue(verify_report(report))
        record = report['report']['results'][0]
        self.assertEqual(record['status'], 'ok')
        self.assertEqual(record['result']['predictions'], [1, 2, 5, 7])
        self.assertEqual(record['result']['integral'], 12)

    def test_vector_exchange(self):
        plan = [self.example, dict(
            id='summary', operation='describe',
            parameters={'values': {'$ref': self.example['id'],
                                    'field': 'predictions', 'kind': 'vector'}})]
        report = run_plan(plan)
        self.assertTrue(verify_report(report))
        result = report['report']['results'][1]
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['result']['mean'], 3.75)

    def test_invalid_domain_isolated(self):
        plan = [dict(id='bad', operation='linear_interpolate',
                     parameters={'x': [0, 1], 'y': [1, 2], 'points': [2]}),
                self.example]
        report = run_plan(plan)
        self.assertTrue(verify_report(report))
        self.assertEqual([r['status'] for r in report['report']['results']],
                         ['error', 'ok'])

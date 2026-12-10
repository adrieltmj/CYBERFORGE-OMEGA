"""Regression tests for the fixed scientific operation registry."""
import unittest
from omega_operations import OPERATIONS, SIGNATURES, bind_parameters
from omega_catalog import catalog
from omega_workbench import OPERATIONS as LEGACY, run_plan, verify_report


class OperationRegistryTests(unittest.TestCase):
    def test_read_only_registry(self):
        self.assertIs(LEGACY, OPERATIONS)
        self.assertEqual(set(OPERATIONS), set(SIGNATURES))
        with self.assertRaises(TypeError):
            OPERATIONS['unregistered'] = ('CORE', lambda: None)
        with self.assertRaises(TypeError):
            SIGNATURES['describe'] = None

    def test_catalogue_signatures(self):
        for module in catalog()['modules']:
            for op in module['operations']:
                self.assertEqual(OPERATIONS[op['name']][0], module['id'])
                bind_parameters(op['name'], op['example']['parameters'])
        with self.assertRaises(TypeError):
            bind_parameters('describe', {})
        with self.assertRaises(KeyError):
            bind_parameters('unregistered', {})

    def test_invalid_signature_isolated(self):
        plan = [dict(id='bad', operation='describe', parameters={}),
                dict(id='good', operation='describe', parameters={'values':[1,2,3]})]
        report = run_plan(plan)
        self.assertTrue(verify_report(report))
        self.assertEqual([r['status'] for r in report['report']['results']], ['error','ok'])
        self.assertEqual(report['report']['results'][1]['result']['mean'], 2)

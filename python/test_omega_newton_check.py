"""Regression tests for the explicit NEWTON reference acceptance gate."""
import unittest
from unittest.mock import patch
from omega_newton_check import audit_newton, reference_errors


class NewtonAcceptanceTests(unittest.TestCase):
    def test_recursive_comparison(self):
        self.assertEqual(reference_errors({'v':[1.00001,True]}, {'v':[(1,1e-4),True]}), [])
        for actual in (float('nan'), float('inf'), True, '1', 2):
            self.assertTrue(reference_errors(actual, (1,1e-4)))
        self.assertTrue(reference_errors([1], [(1,0),(2,0)]))
        self.assertTrue(reference_errors({}, {'v':(1,0)}))
        self.assertTrue(reference_errors(1, True))

    def test_gate_pass_and_integrity_failure(self):
        fixture = (('demo', {}, {'v':(2,0)}),)
        ops = {'demo':('NEWTON', None)}
        envelope = {'report':{'results':[{'id':'reference','module':'NEWTON',
                    'status':'ok','result':{'v':2}}]}}
        with patch('omega_newton_check.REFERENCES', fixture):
            result = audit_newton(ops, lambda _:envelope, lambda _:True)
            self.assertTrue(result['passed'])
            self.assertFalse(result['industrial_certification'])
            self.assertFalse(audit_newton(ops, lambda _:envelope, lambda _:False)['passed'])
            self.assertFalse(audit_newton({}, lambda _:envelope, lambda _:True)['passed'])

    def test_gate_reports_execution_errors(self):
        def fail(_):
            raise ValueError('invalid input')
        with patch('omega_newton_check.REFERENCES', (('demo', {}, {}),)):
            report = audit_newton({'demo':('NEWTON', None)}, fail, lambda _:True)
        self.assertFalse(report['passed'])
        self.assertEqual(report['results'][0]['errors'], ['execution exception: ValueError'])

    def test_real_reference_inventory_and_results(self):
        from omega_operations import OPERATIONS
        from omega_workbench import run_plan, verify_report
        report = audit_newton(OPERATIONS, run_plan, verify_report)
        self.assertTrue(report['passed'], report)

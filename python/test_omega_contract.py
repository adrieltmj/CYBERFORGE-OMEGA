import unittest
from unittest.mock import patch
from omega_contract import snapshot_parameters, snapshot_result
from omega_workbench import canonical, run_plan, verify_report, OPERATIONS


def describe_plan(*values):
    return [dict(id=f'step{i}', operation='describe', parameters={'values': v})
            for i, v in enumerate(values)]


class ContractTests(unittest.TestCase):
    def test_parameter_snapshot(self):
        source = {'values': [[1, 2]]}
        isolated = snapshot_parameters(source)
        isolated['values'][0][0] = 99
        self.assertEqual(source, {'values': [[1, 2]]})

    def test_result_snapshot(self):
        source = {'values': [[1, 2]]}
        isolated = snapshot_result(source, canonical)
        source['values'][0][0] = 99
        self.assertEqual(isolated, {'values': [[1, 2]]})

    def test_result_rejection(self):
        for value in (None, [], 42, {'x': float('nan')},
                      {'x': float('inf')}, {'x': 'a' * 65536}):
            with self.subTest(kind=type(value).__name__):
                with self.assertRaises(ValueError):
                    snapshot_result(value, canonical)

    def test_engine_mutation_does_not_change_plan(self):
        def mutate(values):
            values[0] = 99
            return {'mean': 1}
        with patch('omega_workbench.OPERATIONS', dict(OPERATIONS, describe=('CORE', mutate))):
            report = run_plan(describe_plan([1, 2]))
        self.assertEqual(report['report']['plan'][0]['parameters']['values'], [1, 2])
        self.assertTrue(verify_report(report))

    def test_reused_engine_result_is_detached(self):
        shared = {'values': [0]}
        def reuse(values):
            shared['values'][0] = values[0]
            return shared
        with patch('omega_workbench.OPERATIONS', dict(OPERATIONS, describe=('CORE', reuse))):
            report = run_plan(describe_plan([1], [2]))
        shared['values'][0] = 99
        self.assertEqual([r['result']['values'] for r in report['report']['results']], [[1], [2]])
        self.assertTrue(verify_report(report))

    def test_non_object_result_is_local_error(self):
        def bad(values):
            return [] if values == [1] else {'mean': 2}
        with patch('omega_workbench.OPERATIONS', dict(OPERATIONS, describe=('CORE', bad))):
            report = run_plan(describe_plan([1], [2]))
        self.assertEqual([r['status'] for r in report['report']['results']], ['error', 'ok'])
        self.assertTrue(verify_report(report))

    def test_recursive_result_is_local_error(self):
        def recursive(values):
            if values == [1]:
                return {'x': nest(1200)}
            return {'mean': 2}
        def nest(depth):
            value = []
            for _ in range(depth):
                value = [value]
            return value
        with patch('omega_workbench.OPERATIONS', dict(OPERATIONS, describe=('CORE', recursive))):
            report = run_plan(describe_plan([1], [2]))
        self.assertEqual([r['status'] for r in report['report']['results']], ['error', 'ok'])
        self.assertTrue(verify_report(report))

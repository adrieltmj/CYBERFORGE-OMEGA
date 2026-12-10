import unittest
from unittest.mock import patch
from omega_errors import ERROR_CODES, LEGACY_STEP_MESSAGE, classify_step_error
from omega_events import EventJournal
from omega_workbench import OPERATIONS, run_plan, verify_report


def block(key, **params):
    return dict(id=key, operation='describe', parameters=params)


def finished(journal):
    return [e for e in journal.snapshot()['events'] if e['kind'] == 'operation_finished']


class ScientificErrorTests(unittest.TestCase):
    def test_classification(self):
        for stage, error, expected in (
                ('reference', ValueError(), 'REFERENCE_REJECTED'),
                ('parameters', TypeError(), 'PARAMETERS_REJECTED'),
                ('execution', OverflowError(), 'NUMERIC_ERROR'),
                ('execution', ValueError(), 'EXECUTION_REJECTED'),
                ('result', TypeError(), 'RESULT_REJECTED'),
                ('result', RecursionError(), 'DEPTH_LIMIT')):
            self.assertEqual(classify_step_error(stage, error), expected)
            self.assertIn(expected, ERROR_CODES)

    def test_unsupported_classification(self):
        for stage, error in (('unknown', ValueError()), ('execution', RuntimeError())):
            with self.assertRaises(ValueError):
                classify_step_error(stage, error)

    def test_missing_parameter_and_failed_reference(self):
        plan = [block('a'), block('b', values={'$ref': 'a', 'field': 'mean', 'kind': 'vector'}),
                block('c', values=[2])]
        journal = EventJournal()
        report = run_plan(plan, events=journal)
        self.assertTrue(verify_report(report))
        self.assertEqual(report, run_plan(plan))
        self.assertEqual([e.get('error_code') for e in finished(journal)],
                         ['PARAMETERS_REJECTED', 'REFERENCE_REJECTED', None])
        self.assertEqual(report['report']['results'][0]['error'], LEGACY_STEP_MESSAGE)

    def test_numeric_failure(self):
        def engine(values):
            raise OverflowError('private numeric detail')
        journal = EventJournal()
        with patch('omega_workbench.OPERATIONS', dict(OPERATIONS, describe=('CORE', engine))):
            report = run_plan([block('private-id', values=[1])], events=journal)
        self.assertTrue(verify_report(report))
        self.assertEqual(finished(journal)[0]['error_code'], 'NUMERIC_ERROR')
        self.assertNotIn('private numeric detail', str(journal.snapshot()))
        self.assertNotIn('private-id', str(journal.snapshot()))

    def test_result_rejected_and_following_step_runs(self):
        def engine(values):
            return [] if values == [1] else {'mean': 2}
        journal = EventJournal()
        with patch('omega_workbench.OPERATIONS', dict(OPERATIONS, describe=('CORE', engine))):
            report = run_plan([block('a', values=[1]), block('b', values=[2])], events=journal)
        self.assertTrue(verify_report(report))
        self.assertEqual([e.get('error_code') for e in finished(journal)],
                         ['RESULT_REJECTED', None])

    def test_unexpected_failure_propagates(self):
        def engine(values):
            raise RuntimeError('private internal detail')
        journal = EventJournal()
        with patch('omega_workbench.OPERATIONS', dict(OPERATIONS, describe=('CORE', engine))):
            with self.assertRaises(RuntimeError):
                run_plan([block('a', values=[1])], events=journal)
        self.assertEqual(journal.snapshot()['events'][-1]['kind'], 'plan_failed')
        self.assertNotIn('private internal detail', str(journal.snapshot()))

    def test_invalid_event_code(self):
        journal = EventJournal()
        for status, code in (('ok', 'NUMERIC_ERROR'), ('error', 'secret'),
                             (None, 'DEPTH_LIMIT'), ('error', [])):
            with self.assertRaises(ValueError):
                journal.operation(1, 1, 'CORE', 'describe', status, error_code=code)
        self.assertEqual(journal.snapshot()['events'], [])

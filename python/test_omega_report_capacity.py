import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from omega_control import ReportStore
from omega_events import EventJournal
from omega_persistent_tasks import PersistentTasks
from omega_workbench import (OPERATIONS, REPORT_LIMIT, canonical, report_capacity,
                             run_plan, validate_plan, verify_report)


def block(key, **params):
    return dict(id=key, operation='describe', parameters=params)


def oversized_plan():
    plan = [block('large', values=[''])]
    plan[0]['parameters']['values'][0] = 'x' * (REPORT_LIMIT - 16 - len(canonical(plan).encode()))
    return plan


class ReportCapacityTests(unittest.TestCase):
    def test_reservation(self):
        plan = validate_plan([block('a', values=[1])])
        info = report_capacity(plan)
        self.assertTrue(info['report_admissible'])
        self.assertEqual(info['report_reserved_bytes'] + info['report_available_bytes'], REPORT_LIMIT)

    def test_oversized_reservation_rejected_before_solver(self):
        plan = oversized_plan()
        self.assertFalse(report_capacity(validate_plan(plan))['report_admissible'])
        journal = EventJournal()
        with patch('omega_workbench._run_validated_plan') as execute:
            with self.assertRaises(ValueError):
                run_plan(plan, events=journal)
            execute.assert_not_called()
        self.assertEqual(journal.snapshot()['events'], [])

    def test_aggregate_output_and_independent_step(self):
        def engine(values):
            return {'data': 'x' * 34000} if values[0] < 3 else {'mean': 3}
        journal = EventJournal()
        plan = [block(str(i), values=[i]) for i in (1, 2, 3)]
        with patch('omega_workbench.OPERATIONS', dict(OPERATIONS, describe=('CORE', engine))):
            report = run_plan(plan, events=journal)
        self.assertEqual([r['status'] for r in report['report']['results']], ['ok', 'error', 'ok'])
        self.assertTrue(verify_report(report))
        self.assertLessEqual(len(canonical(report).encode()), REPORT_LIMIT)
        finished = [e for e in journal.snapshot()['events'] if e['kind'] == 'operation_finished']
        self.assertEqual(finished[1]['error_code'], 'RESULT_REJECTED')

    def test_rejected_result_not_exported(self):
        def engine(values):
            return {'data': 'x' * 34000, 'mean': 1}
        plan = [block('a', values=[1]), block('b', values=[2]),
                block('c', values={'$ref': 'b', 'field': 'mean'})]
        journal = EventJournal()
        with patch('omega_workbench.OPERATIONS', dict(OPERATIONS, describe=('CORE', engine))):
            report = run_plan(plan, events=journal)
        self.assertEqual([r['status'] for r in report['report']['results']], ['ok', 'error', 'error'])
        self.assertTrue(verify_report(report))
        finished = [e for e in journal.snapshot()['events'] if e['kind'] == 'operation_finished']
        self.assertEqual(finished[2]['error_code'], 'REFERENCE_REJECTED')

    def test_queue_rejects_unreportable_plan(self):
        with tempfile.TemporaryDirectory() as d:
            q = PersistentTasks(ReportStore(Path(d) / 'db'))
            with self.assertRaises(ValueError):
                q.enqueue(oversized_plan())
            self.assertEqual(q.snapshot()['pending'], [])

    def test_small_report_unchanged_by_observation(self):
        plan = [block('a', values=[1, 3])]
        report = run_plan(plan)
        self.assertEqual(report, run_plan(plan, events=EventJournal()))
        self.assertEqual(report['report']['results'][0]['result']['mean'], 2)
        self.assertTrue(verify_report(report))

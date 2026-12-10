import tempfile
import unittest
from pathlib import Path

from omega_events import EventJournal
from omega_observability import summarize_events
from omega_workbench import run_plan
from test_omega_release import running


def operation(kind, run, time, status=None, code=None):
    event = dict(kind=kind, run=run, index=1, module='CORE',
                 operation='describe', elapsed_ms=time)
    if status is not None:
        event['status'] = status
    if code is not None:
        event['error_code'] = code
    return event


class ObservabilityTests(unittest.TestCase):
    def test_empty(self):
        report = summarize_events(EventJournal().snapshot())
        self.assertEqual(report['finished'], 0)
        self.assertIsNone(report['success_rate'])
        self.assertIsNone(report['timing']['median_ms'])
        self.assertEqual(report['modules'], {})

    def test_interleaved_runs(self):
        events = [operation('operation_started', 1, 1),
                  operation('operation_started', 2, 2),
                  operation('operation_finished', 2, 5, 'error', 'NUMERIC_ERROR'),
                  operation('operation_finished', 1, 9, 'ok')]
        report = summarize_events({'events': events, 'dropped': 0})
        self.assertEqual((report['ok'], report['error'], report['success_rate']), (1, 1, .5))
        self.assertEqual(report['timing'], {'samples': 2, 'mean_ms': 5.5,
                                           'median_ms': 5.5, 'max_ms': 8})
        self.assertEqual(report['error_counts'], {'NUMERIC_ERROR': 1})
        self.assertEqual(report['modules']['CORE']['timing'], report['timing'])

    def test_missing_and_negative_intervals(self):
        events = [operation('operation_finished', 1, 2, 'ok'),
                  operation('operation_started', 2, 5),
                  operation('operation_finished', 2, 4, 'error'),
                  operation('operation_started', 3, 8)]
        report = summarize_events({'events': events, 'dropped': 7})
        self.assertEqual(report['dropped_events'], 7)
        self.assertEqual(report['unmatched_finishes'], 2)
        self.assertEqual(report['starts_without_retained_finish'], 1)
        self.assertEqual(report['timing']['samples'], 0)
        self.assertEqual(report['error_counts'], {'UNCLASSIFIED': 1})

    def test_retention_and_privacy(self):
        journal = EventJournal()
        plan = [dict(id='private-label', operation='describe', parameters={'values': [1]})]
        for _ in range(40):
            run_plan(plan, events=journal)
        report = summarize_events(journal.snapshot())
        self.assertEqual(report['retained_events'], 128)
        self.assertEqual(report['dropped_events'], 32)
        self.assertEqual(report['finished'], 32)
        self.assertNotIn('private-label', str(report))
        self.assertNotIn('parameters', str(report))
        self.assertEqual(report['timing']['samples'], 32)

    def test_loopback_summary(self):
        with tempfile.TemporaryDirectory() as directory, running(Path(directory) / 'db') as req:
            self.assertEqual(req('/api/events/summary')['finished'], 0)
            plan = [dict(id='a', operation='describe', parameters={'values': [1]}),
                    dict(id='b', operation='describe', parameters={})]
            req('/api/plan', plan)
            summary = req('/api/events/summary')
            self.assertEqual((summary['finished'], summary['ok'], summary['error']), (2, 1, 1))
            self.assertEqual(summary['error_counts'], {'PARAMETERS_REJECTED': 1})
            self.assertEqual(summary['plan_computed_events'], 1)
            self.assertEqual(summary, summarize_events(req('/api/events')))

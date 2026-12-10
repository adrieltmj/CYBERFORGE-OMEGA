import tempfile
import unittest
from pathlib import Path
from omega_events import EventJournal
from omega_workbench import run_plan
from test_omega_release import running

PLAN = [dict(id='private-label', operation='describe', parameters={'values':[4, 6]}),
        dict(id='bad', operation='describe', parameters={})]


class EventTests(unittest.TestCase):
    def test_events_preserve_report_and_hide_inputs(self):
        journal = EventJournal()
        self.assertEqual(run_plan(PLAN, events=journal), run_plan(PLAN))
        events = journal.snapshot()['events']
        self.assertEqual([e['kind'] for e in events], ['plan_started', 'operation_started',
            'operation_finished', 'operation_started', 'operation_finished', 'plan_computed'])
        self.assertEqual([e['status'] for e in events if e['kind']=='operation_finished'], ['ok','error'])
        self.assertEqual(events[-1]['errors'], 1)
        self.assertNotIn('private-label', str(events))
        self.assertTrue(all('parameters' not in e and 'result' not in e for e in events))

    def test_retention_and_snapshot_copy(self):
        journal = EventJournal()
        for _ in range(30): run_plan(PLAN, events=journal)
        s = journal.snapshot()
        self.assertEqual(len(s['events']), 128)
        self.assertEqual(s['dropped'], 52)
        self.assertEqual([e['sequence'] for e in s['events']], list(range(53,181)))
        s['events'][0]['kind'] = 'changed'
        self.assertNotEqual(journal.snapshot()['events'][0]['kind'], 'changed')

    def test_invalid_plan_and_failed_context(self):
        journal = EventJournal()
        with self.assertRaises(ValueError): run_plan([], events=journal)
        self.assertEqual(journal.snapshot()['events'], [])
        with self.assertRaises(RuntimeError):
            with journal.plan('direct', 1): raise RuntimeError('private detail')
        self.assertEqual(journal.snapshot()['events'][-1]['kind'], 'plan_failed')
        self.assertNotIn('private detail', str(journal.snapshot()))

    def test_http_direct_queue_and_restart(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'db'
            with running(path) as req:
                self.assertEqual(req('/api/events')['events'], [])
                req('/api/plan', PLAN)
                req('/api/jobs', PLAN)
                req('/api/jobs/run', {})
                entries = req('/api/events')['events']
                self.assertEqual([e['source'] for e in entries if e['kind']=='plan_started'], ['direct','queue'])
                self.assertEqual([e['errors'] for e in entries if e['kind']=='plan_computed'], [1,1])
            with running(path) as req:
                self.assertEqual(req('/api/events')['events'], [])
                self.assertEqual(len(req('/api/plans')), 2)

import hashlib
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from omega_backup import verify_database
from omega_control import ReportStore
from omega_events import EventJournal
from omega_persistent_tasks import PersistentTasks
from omega_registry import ModelRegistry
from omega_task_integrity import validate_queued_plan
from omega_workbench import canonical


PLAN = [dict(id='stats', operation='describe', parameters={'values': [1, 2, 3]})]


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'db'
        self.store = ReportStore(self.path)
        self.queue = PersistentTasks(self.store)
        ModelRegistry(self.store)

    def test_shared_validation(self):
        raw = canonical(PLAN)
        digest = hashlib.sha256(raw.encode()).hexdigest()
        self.assertEqual(validate_queued_plan(raw, digest, 1), PLAN)
        for args in ((raw, digest, 2), (raw, 'wrong', 1), ('x' * 65537, digest, 1)):
            with self.assertRaises(ValueError):
                validate_queued_plan(*args)

    def test_count_mismatch_not_executed(self):
        self.queue.enqueue(PLAN)
        with closing(self.store.connect()) as db, db:
            db.execute('UPDATE atlas_tasks SET operations=2')
        with self.assertRaises(ValueError):
            verify_database(self.path)
        journal = EventJournal()
        with patch('omega_persistent_tasks.run_plan') as execute:
            self.assertEqual(self.queue.run_next(self.store, events=journal)['state'], 'failed')
            execute.assert_not_called()
        self.assertEqual(journal.snapshot()['events'], [])
        self.assertEqual(self.store.history('plan'), [])

    def test_invalid_metadata_preserved(self):
        self.queue.enqueue(PLAN)
        with closing(self.store.connect()) as db, db:
            db.execute('UPDATE atlas_tasks SET errors=1')
        with patch('omega_persistent_tasks.run_plan') as execute:
            with self.assertRaises(ValueError):
                self.queue.run_next(self.store)
            execute.assert_not_called()
        with closing(self.store.connect()) as db:
            self.assertEqual(db.execute('SELECT state,errors FROM atlas_tasks').fetchone(), ('queued', 1))
        self.assertEqual(self.store.history('plan'), [])

    def test_rollback_after_finish_and_restart(self):
        task = self.queue.enqueue(PLAN)
        original = self.queue._finish
        def interrupted(*args, **kwargs):
            original(*args, **kwargs)
            raise sqlite3.OperationalError('injected failure after completion update')
        with patch.object(self.queue, '_finish', side_effect=interrupted):
            with self.assertRaises(sqlite3.OperationalError):
                self.queue.run_next(self.store)
        reopened = ReportStore(self.path)
        queue = PersistentTasks(reopened)
        self.assertEqual(queue.snapshot()['pending'], [task])
        self.assertEqual(queue.snapshot()['history'], [])
        self.assertEqual(reopened.history('plan'), [])
        self.assertEqual(verify_database(self.path)['queued_tasks'], 1)
        done = queue.run_next(reopened)
        self.assertEqual(done['state'], 'completed')
        self.assertEqual(len(reopened.history('plan')), 1)
        self.assertEqual(done['sha256'], reopened.history('plan')[0]['sha256'])

    def test_interrupt_before_report_preserves_task(self):
        task = self.queue.enqueue(PLAN)
        with patch('omega_persistent_tasks.run_plan', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.queue.run_next(self.store)
        reopened = ReportStore(self.path)
        queue = PersistentTasks(reopened)
        self.assertEqual(queue.snapshot()['pending'], [task])
        self.assertEqual(reopened.history('plan'), [])
        self.assertEqual(queue.run_next(reopened)['state'], 'completed')

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from omega_control import ReportStore
from omega_persistent_tasks import PersistentTasks

PLAN=[{'id':'stats','operation':'describe','parameters':{'values':[1,2,3]}}]


class PersistentTaskTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'db'; self.store=ReportStore(self.path)
        self.q=PersistentTasks(self.store)

    def test_restart(self):
        a=self.q.enqueue(PLAN); b=self.q.enqueue(PLAN)
        store=ReportStore(self.path); q=PersistentTasks(store)
        self.assertEqual(q.snapshot()['pending'],[a,b])
        r=q.run_next(store); self.assertEqual(r['state'],'completed')
        self.assertEqual(r['sha256'],store.history('plan')[0]['sha256'])
        self.assertEqual(PersistentTasks(ReportStore(self.path)).snapshot()['history'],[r])
        self.assertEqual(q.enqueue(PLAN)['id'],3)

    def test_capacity_and_cancel(self):
        for _ in range(8): self.q.enqueue(PLAN)
        with self.assertRaises(ValueError): self.q.enqueue(PLAN)
        self.assertEqual(self.q.cancel(1)['state'],'cancelled')
        self.assertEqual(self.q.enqueue(PLAN)['id'],9)

    def test_atomic_failure(self):
        self.q.enqueue(PLAN)
        original=self.store.save_in_transaction
        def fail(db,kind,value):
            original(db,kind,value)
            raise sqlite3.OperationalError('injected failure')
        with patch.object(self.store,'save_in_transaction',side_effect=fail):
            with self.assertRaises(sqlite3.OperationalError): self.q.run_next(self.store)
        self.assertEqual(len(self.q.snapshot()['pending']),1)
        self.assertEqual(self.store.history('plan'),[])
        self.assertEqual(self.q.run_next(self.store)['state'],'completed')

    def test_corruption(self):
        self.q.enqueue(PLAN)
        with closing(self.store.connect()) as db, db: db.execute("UPDATE atlas_tasks SET plan='[]'")
        self.assertEqual(self.q.run_next(self.store)['state'],'failed')
        self.assertEqual(self.store.history('plan'),[])

    def test_history_retention(self):
        for _ in range(35): self.q.cancel(self.q.enqueue(PLAN)['id'])
        self.assertEqual([r['id'] for r in self.q.snapshot()['history']],list(range(4,36)))

    def test_partial(self):
        self.q.enqueue([{'id':'bad','operation':'describe','parameters':{'values':[]}}])
        r=self.q.run_next(self.store)
        self.assertEqual((r['state'],r['errors']),('partial',1))

    def test_empty(self):
        with self.assertRaises(ValueError): self.q.run_next(self.store)
        with self.assertRaises(ValueError): self.q.cancel(1)
        with self.assertRaises(ValueError): self.q.enqueue([])

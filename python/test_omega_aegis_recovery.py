import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from omega_control import create_server
from omega_aegis_recovery import inventory,resume
from omega_persistent_tasks import QueueChanged
from omega_cpu_policy import AdmissionPaused

PLAN=[{'id':'stats','operation':'describe','parameters':{'values':[1,2,3]}}]

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'db.sqlite3'
        self.server=create_server(0,self.path)
        self.addCleanup(self.server.server_close)
        self.tasks=self.server.tasks
    def retry(self,item,confirm=True):
        with patch('omega_aegis_recovery.check_admission'):
            return resume(self.tasks,self.server.autotune,task_id=item['id'],
                          plan_sha256=item['plan_sha256'],confirm=confirm)
    def test_restart_and_no_duplicate_commit(self):
        self.tasks.enqueue(PLAN)
        with create_server(0,self.path) as reopened:
            self.tasks=reopened.tasks
            item=inventory(self.tasks)['pending'][0]
            self.assertEqual(self.retry(item)['state'],'completed')
            with self.assertRaises(QueueChanged):self.retry(item)
            self.assertEqual(len(self.tasks.store.history('plan')),1)
    def test_inventory_read_only(self):
        self.tasks.enqueue(PLAN)
        before=self.tasks.snapshot()
        report=inventory(self.tasks)
        self.assertFalse(report['automatic_execution'])
        self.assertEqual(report['pending'][0]['id'],before['pending'][0]['id'])
        self.assertEqual(before,self.tasks.snapshot())
    def test_confirmation(self):
        self.tasks.enqueue(PLAN)
        with self.assertRaises(ValueError):self.retry(inventory(self.tasks)['pending'][0],False)
    def test_changed_priority(self):
        self.tasks.enqueue(PLAN);b=self.tasks.enqueue(PLAN)
        old=inventory(self.tasks)['pending'][0]
        self.tasks.prioritize(b['id'],2)
        with self.assertRaises(QueueChanged):self.retry(old)
    def test_corrupt_plan(self):
        self.tasks.enqueue(PLAN)
        with closing(self.tasks.store.connect()) as db,db:db.execute("UPDATE atlas_tasks SET plan='[]'")
        with self.assertRaises(ValueError):inventory(self.tasks)
    def test_pressure_preserves_queue(self):
        self.tasks.enqueue(PLAN);item=inventory(self.tasks)['pending'][0]
        with patch('omega_aegis_recovery.check_admission',side_effect=AdmissionPaused('pressure')):
            with self.assertRaises(AdmissionPaused):
                resume(self.tasks,self.server.autotune,task_id=item['id'],plan_sha256=item['plan_sha256'],confirm=True)
        self.assertEqual(len(inventory(self.tasks)['pending']),1)
    def test_wrong_digest(self):
        self.tasks.enqueue(PLAN);item=inventory(self.tasks)['pending'][0]
        item['plan_sha256']='0'*64
        with self.assertRaises(QueueChanged):self.retry(item)

import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from omega_backup import snapshot, verify_database
from omega_control import ReportStore, create_server
from omega_registry import ModelRegistry
from omega_persistent_tasks import PersistentTasks
from test_omega_registry import report


class BackupTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.src=Path(tmp.name)/'live.db'; self.dst=Path(tmp.name)/'copy.db'
        with create_server(0,self.src) as server:
            r=report(42); server.store.save('plan',r)
            self.key=server.registry.pin(r['sha256'],'m')['id']
            server.tasks.enqueue([dict(id='stats',operation='describe',parameters={'values':[1,2,3]})])

    def test_snapshot_and_reopen(self):
        r=snapshot(self.src,self.dst)
        self.assertEqual(r,{'reports':{'mission':0,'plan':1,'benchmark':0},'queued_tasks':1,'finished_tasks':0,'models':1,'tables':0,'datasets':0,'dataset_versions':0,'workers':0,'recovery_jobs':0,'receipt_channels':0,'projects':0,'experiments':0,'experiment_revisions':0})
        self.assertEqual(verify_database(self.dst),r)
        store=ReportStore(self.dst)
        self.assertEqual(ModelRegistry(store).list()[0]['id'],self.key)
        self.assertEqual(PersistentTasks(store).snapshot()['pending'][0]['id'],1)
        restored=self.dst.with_name('restored.db'); self.assertEqual(snapshot(self.dst,restored),r)

    def test_existing_destination(self):
        self.dst.write_bytes(b'keep')
        with self.assertRaises(FileExistsError): snapshot(self.src,self.dst)
        self.assertEqual(self.dst.read_bytes(),b'keep')
        with self.assertRaises(FileExistsError): snapshot(self.src,self.src)

    def test_corrupt_report(self):
        with closing(ReportStore(self.src).connect()) as db,db: db.execute("UPDATE omega_reports SET payload='{}'")
        with self.assertRaises(ValueError): snapshot(self.src,self.dst)
        self.assertFalse(self.dst.exists())

    def test_corrupt_task(self):
        with closing(ReportStore(self.src).connect()) as db,db: db.execute("UPDATE atlas_tasks SET digest='bad'")
        with self.assertRaises(ValueError): verify_database(self.src)

    def test_corrupt_model(self):
        with closing(ReportStore(self.src).connect()) as db,db: db.execute("UPDATE omega_models SET payload='{}'")
        with self.assertRaises(ValueError): verify_database(self.src)

    def test_missing_source(self):
        from sqlite3 import OperationalError
        missing=self.src.with_name('missing.db')
        with self.assertRaises(OperationalError): snapshot(missing,self.dst)
        self.assertFalse(missing.exists()); self.assertFalse(self.dst.exists())

    def test_corrupt_finished_task_metadata(self):
        store = ReportStore(self.src)
        tasks = PersistentTasks(store)
        done = tasks.run_next(store)
        self.assertEqual(done['state'], 'completed')
        self.assertEqual(verify_database(self.src)['finished_tasks'], 1)
        with closing(store.connect()) as db, db:
            db.execute("UPDATE atlas_tasks SET errors=1 WHERE state='completed'")
        with self.assertRaises(ValueError):
            verify_database(self.src)
        with self.assertRaises(ValueError):
            snapshot(self.src,self.dst)
        self.assertFalse(self.dst.exists())

"""Host-only fault injection; no native compilation, network or device claims."""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from omega_control import create_server
from omega_aegis_recovery import inventory,resume
from omega_android_incidents import IncidentJournal,LIMIT
from omega_persistent_tasks import QueueChanged

PLAN=[{'id':'s','operation':'describe','parameters':{'values':[1,2,3]}}]

class FaultTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.db=self.root/'db.sqlite3'
        self.server=create_server(0,self.db)
        self.addCleanup(self.server.server_close)
        self.tasks=self.server.tasks

    def test_process_exit_before_commit(self):
        item=self.tasks.enqueue(PLAN)
        script="""import os,sqlite3,sys
db=sqlite3.connect(sys.argv[1],timeout=5)
db.execute('BEGIN IMMEDIATE')
db.execute("UPDATE atlas_tasks SET state='completed' WHERE id=?", (int(sys.argv[2]),))
os._exit(23)
"""
        child=subprocess.run([sys.executable,'-c',script,str(self.db),str(item['id'])],timeout=15,capture_output=True)
        self.assertEqual(child.returncode,23)
        self.assertEqual(inventory(self.tasks)['pending'][0]['id'],item['id'])
        self.assertEqual(self.tasks.store.history('plan'),[])
        self.assertEqual(self.tasks.run_next(self.tasks.store)['state'],'completed')
        self.assertEqual(len(self.tasks.store.history('plan')),1)

    def test_concurrent_resume_one_commit(self):
        self.tasks.enqueue(PLAN)
        item=inventory(self.tasks)['pending'][0]
        gate=threading.Barrier(2);results=[];errors=[]
        def worker():
            try:
                gate.wait(timeout=5)
                r=resume(self.tasks,self.server.autotune,task_id=item['id'],
                         plan_sha256=item['plan_sha256'],confirm=True)
                results.append(r['state'])
            except QueueChanged:results.append('stale')
            except Exception as e:errors.append(type(e).__name__)
        with patch('omega_aegis_recovery.check_admission'):
            threads=[threading.Thread(target=worker,daemon=True) for _ in range(2)]
            for t in threads:t.start()
            for t in threads:t.join(15)
        self.assertFalse(any(t.is_alive() for t in threads))
        self.assertEqual(errors,[])
        self.assertCountEqual(results,['completed','stale'])
        self.assertEqual(len(self.tasks.store.history('plan')),1)

    def test_concurrent_journal_retention(self):
        j=IncidentJournal(self.root);errors=[]
        def worker():
            try:
                for _ in range(16):IncidentJournal(self.root).record('renderer_retry')
            except Exception as e:errors.append(type(e).__name__)
        threads=[threading.Thread(target=worker,daemon=True) for _ in range(3)]
        for t in threads:t.start()
        for t in threads:t.join(15)
        self.assertFalse(any(t.is_alive() for t in threads))
        self.assertEqual(errors,[])
        rows=j.summary()['events']
        self.assertEqual(len(rows),LIMIT)
        self.assertEqual([r['sequence'] for r in rows],list(range(17,49)))

    def test_report_integrity_refusal(self):
        self.tasks.enqueue(PLAN);self.tasks.run_next(self.tasks.store)
        with closing(self.tasks.store.connect()) as db,db:
            db.execute("UPDATE omega_reports SET digest=?",('0'*64,))
        with self.assertRaises(ValueError):inventory(self.tasks)

import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from omega_control import create_server
from omega_logos_memory import LogosMemory,audit_logos_memory
from omega_backup import verify_database,snapshot
from omega_workbench import run_plan

PLAN=[dict(id='a',operation='dot',parameters=dict(left=[2],right=[3]))]
CLAIMS=[dict(id='c1',operation_id='a',field='dot',value=7,abs_tolerance=0)]

class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'db'
        self.server=create_server(0,self.path)
        self.memory=self.server.logos_memory
        self.report=run_plan(PLAN)
    def tearDown(self):
        self.server.server_close()
        self.tmp.cleanup()
    def archive(self,title='Product test',confirm=True):
        return self.memory.archive(title,['math'],self.report,CLAIMS,confirm)
    def test_consent_and_persistence(self):
        with self.assertRaises(ValueError):self.archive(confirm=False)
        self.assertEqual(self.memory.search()['count'],0)
        r=self.archive()
        self.assertEqual(r['review_summary']['contradicts_record'],1)
        reopened=LogosMemory(self.server.store)
        self.assertEqual(reopened.search('MATH product')['count'],1)
        out=reopened.recall(r['id'])
        self.assertEqual(out['review']['rows'][0]['suggested_recorded_value'],6)
        self.assertEqual(out['source_plan'],PLAN)
        self.assertTrue(self.archive()['duplicate'])
    def test_original_report_not_required_in_history(self):
        r=self.archive()
        self.assertEqual(self.server.store.history('plan'),[])
        self.assertEqual(self.memory.recall(r['id'])['report_sha256'],self.report['sha256'])
    def test_context_local_and_bounded(self):
        r=self.archive()
        with patch('omega_logos.ask') as ask:
            out=self.memory.context([r['id']],'Revisit product')
            ask.assert_not_called()
        self.assertFalse(out['sent'])
        self.assertFalse(out['trained'])
        self.assertIn(self.report['sha256'],out['prompt'])
        with self.assertRaises(ValueError):self.memory.context([r['id']]*2,'test')
    def test_retention_and_removal(self):
        with patch('omega_logos_memory.LIMIT',2):
            a=self.archive('A');self.archive('B')
            with self.assertRaises(ValueError):self.archive('C')
            with self.assertRaises(ValueError):self.memory.remove(a['id'],False)
            self.memory.remove(a['id'],True)
            self.archive('C')
            self.assertEqual(self.memory.search()['count'],2)
            with self.assertRaises(ValueError):self.memory.recall(a['id'])
    def test_backup_and_corruption(self):
        r=self.archive()
        verify_database(self.path)
        dest=Path(self.tmp.name)/'snapshot'
        snapshot(self.path,dest)
        with closing(self.server.store.connect()) as db,db:
            db.execute('UPDATE omega_logos_memory SET payload=? WHERE id=?',('{}',r['id']))
        with self.assertRaises(ValueError):self.memory.recall(r['id'])
        with self.assertRaises(ValueError):verify_database(self.path)
        verify_database(dest)
    def test_read_only_audit_old_database(self):
        with closing(self.server.store.connect()) as db,db:
            db.execute('DROP TABLE omega_logos_memory')
            self.assertEqual(audit_logos_memory(db),0)
        verify_database(self.path)

import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
from omega_control import ReportStore
from omega_backup import snapshot, verify_database
from omega_table_registry import TableRegistry
from test_omega_release import running


def save(req,rows):
    plan = [{'id':'sample','operation':'table_create',
             'parameters':{'columns':[{'name':'id','type':'integer','nullable':False}],
                           'rows':rows}}]
    report = req('/api/plan',plan)
    return {'report_sha256':report['sha256'],'operation_id':'sample'}


class TableRegistryTests(unittest.TestCase):
    def test_http_persistence_and_backup(self):
        with tempfile.TemporaryDirectory() as d:
            src,dst = Path(d)/'source.db',Path(d)/'backup.db'
            with running(src) as req:
                p = save(req,[[1],[2]])
                meta = req('/api/tables/pin',p)
                key = meta['id']
                self.assertFalse(meta['already_registered'])
                self.assertTrue(req('/api/tables/pin',p)['already_registered'])
                self.assertEqual(req('/api/tables/search',{'column':'id'})[0]['id'],key)
                self.assertEqual(req('/api/tables/load',{'id':key})['table']['rows'],[[1],[2]])
                self.assertEqual(req('/api/audit')['tables'],1)
                with self.assertRaises(HTTPError):
                    req('/api/tables/remove',{'id':key,'confirm':False})
            self.assertEqual(snapshot(src,dst)['tables'],1)
            with running(dst) as req:
                self.assertEqual(req('/api/tables')[0]['id'],key)
                self.assertEqual(req('/api/tables/remove',{'id':key,'confirm':True}),{'removed':key})
                self.assertEqual(req('/api/tables'),[])
                self.assertEqual(req('/api/tables/search',{'column':'id'}),[])
            self.assertEqual(verify_database(src)['tables'],1)

    def test_index_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'db'
            with running(path) as req:
                req('/api/tables/pin',save(req,[[1]]))
            store = ReportStore(path)
            with closing(store.connect()) as db,db:
                db.execute('DELETE FROM athena_columns')
            with self.assertRaises(ValueError):
                TableRegistry(store).list()
            with self.assertRaises(ValueError):
                verify_database(path)

    def test_payload_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'db'
            with running(path) as req:
                req('/api/tables/pin',save(req,[[1]]))
            store = ReportStore(path)
            with closing(store.connect()) as db,db:
                db.execute("UPDATE athena_tables SET payload='{}'")
            with self.assertRaises(ValueError):
                verify_database(path)

    def test_registry_limit(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d, running(Path(d)/'db') as req:
            with patch('omega_table_registry.LIMIT',1):
                req('/api/tables/pin',save(req,[[1]]))
                with self.assertRaises(HTTPError):
                    req('/api/tables/pin',save(req,[[2]]))
                self.assertEqual(len(req('/api/tables')),1)

    def test_retained_first_source(self):
        with tempfile.TemporaryDirectory() as d, running(Path(d)/'db') as req:
            first = req('/api/tables/pin',save(req,[[1],[1]]))
            plan = [{'id':'other','operation':'table_create',
                     'parameters':{'columns':[{'name':'id','type':'integer','nullable':False}],
                                   'rows':[[1],[1]]}}]
            report = req('/api/plan',plan)
            second = req('/api/tables/pin',{'report_sha256':report['sha256'],'operation_id':'other'})
            self.assertEqual(first['source_report'],second['source_report'])
            self.assertEqual(second['operation'],'sample')
            self.assertTrue(second['already_registered'])

    def test_legacy_database(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'db'
            with running(path):
                pass
            with closing(ReportStore(path).connect()) as db,db:
                db.execute('DROP TABLE athena_columns')
                db.execute('DROP TABLE athena_tables')
            self.assertEqual(verify_database(path)['tables'],0)
            self.assertEqual(TableRegistry(ReportStore(path)).list(),[])

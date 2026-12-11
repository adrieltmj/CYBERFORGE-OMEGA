import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
from omega_control import ReportStore
from omega_backup import snapshot,verify_database
from test_omega_release import running
from test_omega_table_registry import save


class GovernanceTests(unittest.TestCase):
    def test_version_history_and_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            src,dst=Path(d)/'source',Path(d)/'backup'
            with running(src) as req:
                a=req('/api/tables/pin',save(req,[[1]]))['id']
                b=req('/api/tables/pin',save(req,[[2]]))['id']
                first=req('/api/datasets/publish',{'name':'experiment','table_id':a,'expected_head':None})
                second=req('/api/datasets/publish',{'name':'experiment','table_id':b,
                           'expected_head':first['sha256'],'description':'corrected observations'})
                self.assertEqual(second['previous_sha256'],first['sha256'])
                self.assertEqual(second['version'],2)
                self.assertEqual(req('/api/datasets')[0]['head'],second)
                self.assertEqual(req('/api/audit')['dataset_versions'],2)
                with self.assertRaises(HTTPError):
                    req('/api/tables/remove',{'id':a,'confirm':True})
            self.assertEqual(snapshot(src,dst)['dataset_versions'],2)
            with running(dst) as req:
                history=req('/api/datasets/history',{'name':'experiment'})
                self.assertEqual(history['versions'],[first,second])
                self.assertFalse(history['authenticity_verified'])
                self.assertFalse(history['classification_enforced'])

    def test_conflicts_and_metadata(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            key=req('/api/tables/pin',save(req,[[1]]))['id']
            params={'name':'sample','table_id':key,'expected_head':None}
            v=req('/api/datasets/publish',params)
            for bad in (params,dict(params,expected_head=v['sha256']),
                        dict(params,name='Bad/name'),dict(params,name='other',classification='invalid'),
                        dict(params,name='other',table_id='0'*64)):
                with self.assertRaises(HTTPError):
                    req('/api/datasets/publish',bad)
            self.assertEqual(len(req('/api/datasets/history',{'name':'sample'})['versions']),1)

    def test_tampered_history(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'db'
            with running(path) as req:
                key=req('/api/tables/pin',save(req,[[1]]))['id']
                req('/api/datasets/publish',{'name':'sample','table_id':key,'expected_head':None})
            with closing(ReportStore(path).connect()) as db,db:
                db.execute("UPDATE athena_versions SET payload='{}'")
            with self.assertRaises(ValueError):
                verify_database(path)

    def test_legacy(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'db'
            with running(path):
                pass
            with closing(ReportStore(path).connect()) as db,db:
                db.execute('DROP TABLE athena_versions')
            self.assertEqual(verify_database(path)['dataset_versions'],0)
            with running(path) as req:
                self.assertEqual(req('/api/datasets'),[])

    def test_budget(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            key=req('/api/tables/pin',save(req,[[1]]))['id']
            with patch('omega_table_governance.MAX_HISTORY',1):
                v=req('/api/datasets/publish',{'name':'sample','table_id':key,'expected_head':None})
                with self.assertRaises(HTTPError):
                    req('/api/datasets/publish',{'name':'sample','table_id':key,
                        'expected_head':v['sha256'],'description':'second'})

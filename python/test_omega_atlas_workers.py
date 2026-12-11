import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
from unittest.mock import patch
from omega_control import ReportStore
from omega_backup import snapshot,verify_database
from omega_atlas_workers import WorkerRegistry,PRESENCE_TTL_MS
from test_omega_release import running


def declaration(id='node-1'):
    return {'id':id,'protocol_version':1,'operations':['dot','describe'],
            'credit_limit':8,'plan_bytes_limit':1024}


class WorkerRegistryTests(unittest.TestCase):
    def test_http_lifecycle(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            with patch('omega_atlas_workers._now',return_value=100000):
                a=req('/api/workers/register',{'declaration':declaration()})
                self.assertEqual(a['availability'],'paused')
                b=req('/api/workers/refresh',{'id':'node-1','expected_sha256':a['sha256'],'state':'ready'})
                self.assertEqual(b['availability'],'ready')
                self.assertEqual(b['revision'],2)
                self.assertFalse(b['identity_authenticated'])
                with self.assertRaises(HTTPError):
                    req('/api/workers/refresh',{'id':'node-1','expected_sha256':a['sha256'],'state':'paused'})
                with self.assertRaises(HTTPError):
                    req('/api/workers/remove',{'id':'node-1','expected_sha256':b['sha256'],'confirm':True})
            with patch('omega_atlas_workers._now',return_value=100000+PRESENCE_TTL_MS+1):
                self.assertEqual(req('/api/workers')[0]['availability'],'stale')
                c=req('/api/workers/refresh',{'id':'node-1','expected_sha256':b['sha256'],'state':'paused'})
                with self.assertRaises(HTTPError):
                    req('/api/workers/remove',{'id':'node-1','expected_sha256':c['sha256'],'confirm':False})
                self.assertEqual(req('/api/workers/remove',{'id':'node-1','expected_sha256':c['sha256'],'confirm':True}),{'removed':'node-1'})
                self.assertEqual(req('/api/workers'),[])

    def test_backup_and_restart(self):
        with tempfile.TemporaryDirectory() as d:
            src,dst=Path(d)/'src',Path(d)/'dst'
            with running(src) as req:
                a=req('/api/workers/register',{'declaration':declaration()})
                self.assertEqual(req('/api/audit')['workers'],1)
            self.assertEqual(snapshot(src,dst)['workers'],1)
            with running(dst) as req:
                self.assertEqual(req('/api/workers')[0]['sha256'],a['sha256'])

    def test_tampered_record(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'db'
            with running(path) as req:
                req('/api/workers/register',{'declaration':declaration()})
            with closing(ReportStore(path).connect()) as db,db:
                db.execute("UPDATE atlas_workers SET payload='{}'")
            with self.assertRaises(ValueError):
                verify_database(path)

    def test_capacity_and_invalid(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            with patch('omega_atlas_workers.MAX_WORKERS',1):
                req('/api/workers/register',{'declaration':declaration()})
                for v in (declaration(),declaration('node-2'),dict(declaration('bad'),operations=['atlas_job_manifest'])):
                    with self.assertRaises(HTTPError):
                        req('/api/workers/register',{'declaration':v})
                self.assertEqual(len(req('/api/workers')),1)

    def test_clock_rollback_and_legacy(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'db'
            with running(path):
                pass
            with closing(ReportStore(path).connect()) as db,db:
                db.execute('DROP TABLE atlas_workers')
            self.assertEqual(verify_database(path)['workers'],0)
            registry=WorkerRegistry(ReportStore(path))
            with patch('omega_atlas_workers._now',return_value=1000):
                a=registry.register(declaration())
                registry.refresh('node-1',a['sha256'],'ready')
            with patch('omega_atlas_workers._now',return_value=999):
                self.assertEqual(registry.list()[0]['availability'],'stale')

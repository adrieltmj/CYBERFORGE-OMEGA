import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from urllib.error import HTTPError
from omega_control import ReportStore
from omega_backup import snapshot,verify_database
from omega_atlas_recovery import RecoveryRegistry
from omega_workbench import run_plan,verify_report
from test_omega_release import running


def plan():
    return [{'id':'a','operation':'dot','parameters':{'left':[1,2],'right':[3,4]}},
            {'id':'b','operation':'polynomial','parameters':{'coefficients':[1,2],
             'x':{'$ref':'a','field':'dot'}}}]


class RecoveryTests(unittest.TestCase):
    def test_http_resume_and_commit(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'db'
            with running(path) as req:
                a=req('/api/recovery/create',{'plan':plan()})
                self.assertTrue(req('/api/recovery/create',{'plan':plan()})['already_registered'])
                b=req('/api/recovery/advance',{'id':a['id'],'expected_sha256':a['sha256']})
                self.assertEqual(b['completed_stages'],1)
                self.assertEqual(b['attempts'],[1,0])
                with self.assertRaises(HTTPError):
                    req('/api/recovery/advance',{'id':a['id'],'expected_sha256':a['sha256']})
            with running(path) as req:
                c=req('/api/recovery/advance',{'id':b['id'],'expected_sha256':b['sha256']})
                self.assertEqual(c['state'],'completed')
                self.assertEqual(c['attempts'],[1,1])
                report=req('/api/plans')[-1]
                self.assertTrue(verify_report(report))
                self.assertEqual(report,run_plan(plan()))
                self.assertEqual(c['report_sha256'],report['sha256'])
                self.assertEqual(req('/api/audit')['recovery_jobs'],1)
                with self.assertRaises(HTTPError):
                    req('/api/recovery/advance',{'id':c['id'],'expected_sha256':c['sha256']})

    def test_retry_limit_and_terminal_failure(self):
        with tempfile.TemporaryDirectory() as d:
            registry=RecoveryRegistry(ReportStore(Path(d)/'db'))
            r=registry.create(plan())
            with patch('omega_atlas_recovery.run_plan',side_effect=RuntimeError('interrupted')):
                for i in range(3):
                    r=registry.advance(r['id'],r['sha256'])
                    self.assertEqual(r['attempts'][0],i+1)
            self.assertEqual(r['state'],'failed')
            self.assertEqual(r['last_error'],'retry_limit')
            bad=plan()
            bad[0]['parameters']['left']=[True]
            r=registry.create(bad)
            r=registry.advance(r['id'],r['sha256'])
            self.assertEqual(r['state'],'failed')
            self.assertEqual(r['last_error'],'invalid_stage')

    def test_retry_preserves_prefix(self):
        with tempfile.TemporaryDirectory() as d:
            registry=RecoveryRegistry(ReportStore(Path(d)/'db'))
            r=registry.create(plan())
            r=registry.advance(r['id'],r['sha256'])
            with patch('omega_atlas_recovery.run_plan',side_effect=OSError('temporary')):
                r=registry.advance(r['id'],r['sha256'])
            self.assertEqual(r['attempts'],[1,1])
            self.assertEqual(r['completed_stages'],1)
            r=registry.advance(r['id'],r['sha256'])
            self.assertEqual(r['attempts'],[1,2])
            self.assertEqual(r['state'],'completed')

    def test_rollback_on_interruption(self):
        with tempfile.TemporaryDirectory() as d:
            registry=RecoveryRegistry(ReportStore(Path(d)/'db'))
            r=registry.create(plan())
            with patch('omega_atlas_recovery.run_plan',side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    registry.advance(r['id'],r['sha256'])
            self.assertEqual(registry.list()[0]['sha256'],r['sha256'])
            self.assertEqual(registry.advance(r['id'],r['sha256'])['completed_stages'],1)

    def test_backup_and_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            src,dst=Path(d)/'src',Path(d)/'dst'
            with running(src) as req:
                r=req('/api/recovery/create',{'plan':plan()})
                r=req('/api/recovery/advance',{'id':r['id'],'expected_sha256':r['sha256']})
            self.assertEqual(snapshot(src,dst)['recovery_jobs'],1)
            with running(dst) as req:
                self.assertEqual(req('/api/recovery/load',{'id':r['id']})['sha256'],r['sha256'])
            with closing(ReportStore(dst).connect()) as db,db:
                db.execute("UPDATE atlas_recovery SET digest='bad'")
            with self.assertRaises(ValueError):
                verify_database(dst)
            self.assertEqual(verify_database(src)['recovery_jobs'],1)

    def test_remove_and_capacity(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            with patch('omega_atlas_recovery.LIMIT',1):
                r=req('/api/recovery/create',{'plan':plan()})
                other=plan()
                other[0]['parameters']['left']=[2,3]
                with self.assertRaises(HTTPError):
                    req('/api/recovery/create',{'plan':other})
                p={'id':r['id'],'expected_sha256':r['sha256'],'confirm':False}
                with self.assertRaises(HTTPError):
                    req('/api/recovery/remove',p)
                req('/api/recovery/remove',dict(p,confirm=True))
                self.assertEqual(req('/api/recovery'),[])
                new=req('/api/recovery/create',{'plan':plan()})
                self.assertNotEqual(new['id'],r['id'])

    def test_scope_and_budget(self):
        with tempfile.TemporaryDirectory() as d:
            registry=RecoveryRegistry(ReportStore(Path(d)/'db'),budget=1)
            with self.assertRaises(ValueError):
                registry.create(plan())
            with self.assertRaises(ValueError):
                registry.create([{'id':'bad','operation':'atlas_job_manifest',
                                  'parameters':{'plan':[],'workers':[]}}])

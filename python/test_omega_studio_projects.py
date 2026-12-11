import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
from omega_backup import snapshot,verify_database
from omega_control import ReportStore
from test_omega_release import running


def params():
    return {'project':'research','experiment':'trial','title':'Mesure initiale',
            'plan':[{'id':'x','operation':'dot','parameters':{'left':[1,2],'right':[3,4]}}],
            'expected_head':None}


class ProjectTests(unittest.TestCase):
    def test_revision_and_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            src,dst=Path(d)/'src',Path(d)/'dst'
            with running(src) as req:
                p=params()
                a=req('/api/projects/save',p)
                b=req('/api/projects/save',dict(p,title='Mesure corrigée',expected_head=a['sha256']))
                self.assertEqual(b['revision'],2)
                self.assertEqual(b['previous_sha256'],a['sha256'])
                self.assertEqual(req('/api/projects')[0]['head'],b)
                self.assertEqual(req('/api/audit')['experiment_revisions'],2)
                self.assertEqual(req('/api/audit')['report_counts']['plan'],0)
            self.assertEqual(snapshot(src,dst)['experiment_revisions'],2)
            with running(dst) as req:
                self.assertEqual(req('/api/projects/history',{'project':'research','experiment':'trial'}),[a,b])
                r=req('/api/projects/load',{'project':'research','experiment':'trial','revision':1})
                self.assertEqual(r['plan'],params()['plan'])
                self.assertFalse(r['execution_performed'])

    def test_conflicts_and_validation(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            p=params()
            a=req('/api/projects/save',p)
            for bad in (p,dict(p,expected_head=a['sha256']),dict(p,project='../bad'),
                        dict(p,experiment='other',plan=[]),dict(p,experiment='other',title='')):
                with self.assertRaises(HTTPError):
                    req('/api/projects/save',bad)
            self.assertEqual(req('/api/projects')[0]['revision_count'],1)

    def test_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'db'
            with running(path) as req:
                req('/api/projects/save',params())
            with closing(ReportStore(path).connect()) as db,db:
                db.execute("UPDATE studio_experiments SET digest='bad'")
            with self.assertRaises(ValueError):
                verify_database(path)

    def test_capacity(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            with patch('omega_studio_projects.MAX_HISTORY',1):
                a=req('/api/projects/save',params())
                with self.assertRaises(HTTPError):
                    req('/api/projects/save',dict(params(),title='Next',expected_head=a['sha256']))

    def test_page_and_routes(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            page=req('/projects')
            self.assertIn(b'/api/projects/save',page)
            self.assertNotIn(b'innerHTML',page)
            self.assertIn(b'href="/projects"',req('/studio'))
            self.assertEqual(req('/api/projects'),[])

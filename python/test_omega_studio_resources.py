import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from omega_studio_resources import resource_preview
from omega_workbench import verify_report
from test_omega_release import running


class ResourceStudioTests(unittest.TestCase):
    def test_preview_scope(self):
        with self.assertRaises(ValueError):
            resource_preview('dot',{'left':[1],'right':[1]})
        with self.assertRaises(ValueError):
            resource_preview('atlas_job_manifest',{'plan':[],'workers':[]},budget=1)

    def test_performance_preview(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            before=req('/api/audit')
            example=next(o['example'] for m in req('/api/catalog')['modules']
                         for o in m['operations'] if o['name']=='atlas_performance_compare')
            r=req('/api/resources-studio/preview',{'operation':example['operation'],'parameters':example['parameters']})
            self.assertTrue(verify_report(r['envelope']))
            self.assertEqual(r['envelope']['report']['results'][0]['status'],'ok')
            self.assertFalse(r['persisted'])
            self.assertFalse(r['resources_reserved'])
            self.assertEqual(req('/api/audit'),before)

    def test_invalid_request(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            for p in ({'operation':'dot','parameters':{'left':[1],'right':[1]}},
                      {'operation':'atlas_resource_plan','parameters':{},'extra':True}):
                with self.assertRaises(HTTPError):
                    req('/api/resources-studio/preview',p)

    def test_worker_and_queue_services(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            w=req('/api/workers/register',{'declaration':{'id':'local','protocol_version':1,
                'operations':['dot'],'credit_limit':8,'plan_bytes_limit':1024}})
            self.assertEqual(w['availability'],'paused')
            r=req('/api/workers/refresh',{'id':'local','expected_sha256':w['sha256'],'state':'ready'})
            self.assertEqual(r['availability'],'ready')
            job=req('/api/jobs',[{'id':'a','operation':'dot','parameters':{'left':[1],'right':[2]}}])
            req('/api/jobs/priority',{'id':job['id'],'priority':2})
            self.assertEqual(req('/api/jobs')['pending'][0]['priority'],2)
            self.assertEqual(req('/api/audit')['report_counts']['plan'],0)

    def test_page_and_catalogue(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            page=req('/resources-studio')
            for route in (b'/api/status',b'/api/hardware',b'/api/workers',b'/api/jobs',b'/api/resources-studio/preview'):
                self.assertIn(route,page)
            self.assertNotIn(b'innerHTML',page)
            self.assertIn(b'href="/resources-studio"',req('/studio'))

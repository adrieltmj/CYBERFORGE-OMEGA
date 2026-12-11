import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from omega_atlas_balance import atlas_balance_round
from omega_catalog import catalog
from omega_workbench import run_plan,verify_report
from test_omega_atlas_scheduler import job,worker
from test_omega_release import running


class AtlasBalanceTests(unittest.TestCase):
    def test_prefers_lower_relative_load(self):
        workers=[worker('a',['dot']),worker('b',['dot'])]
        r=atlas_balance_round([job('one')],workers,{'a':120,'b':0})
        self.assertEqual(r['jobs'][0]['worker_id'],'b')
        self.assertEqual(r['workers'][1]['projected_credits'],1)
        self.assertFalse(r['reservations_performed'])

    def test_priority_and_compatibility(self):
        workers=[worker('a',['dot','polynomial']),worker('b',['dot'])]
        jobs=[job('high',priority=2),job('low','polynomial')]
        r=atlas_balance_round(jobs,workers,{'a':0,'b':0})
        self.assertEqual([j['worker_id'] for j in r['jobs']],['b','a'])
        self.assertEqual(r['recommended_count'],2)

    def test_residual_capacity_and_unavailable(self):
        workers=[worker('a',['dot']),worker('b',['dot','polynomial'])]
        r=atlas_balance_round([job('one')],workers,{'a':128,'b':0},['b'])
        self.assertEqual(r['jobs'][0]['reason'],'insufficient_residual_credits')
        self.assertEqual(r['recommended_count'],0)
        r=atlas_balance_round([job('one')],workers,{'a':0,'b':0},['a','b'])
        self.assertEqual(r['jobs'][0]['reason'],'all_eligible_workers_unavailable')

    def test_determinism_and_validation(self):
        workers=[worker('a',['dot']),worker('b',['dot'])]
        jobs=[job('b'),job('a')]
        a=atlas_balance_round(jobs,workers,{'a':0,'b':0})
        b=atlas_balance_round(jobs[::-1],workers[::-1],{'b':0,'a':0})
        self.assertEqual(a,b)
        for used in ({'a':0},{'a':0,'b':129},{'a':True,'b':0}):
            with self.assertRaises(ValueError):
                atlas_balance_round(jobs,workers,used)
        self.assertEqual(atlas_balance_round(jobs,[],{})['deferred_count'],2)

    def test_registry_preview(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            with patch('omega_atlas_workers._now',return_value=1000):
                a=req('/api/workers/register',{'declaration':worker('a',['dot'])})
                req('/api/workers/refresh',{'id':'a','expected_sha256':a['sha256'],'state':'ready'})
                req('/api/workers/register',{'declaration':worker('b',['dot'])})
                params={'jobs':[job('one')],'used_credits':{'a':0,'b':0}}
                r=req('/api/workers/balance',params)
                self.assertEqual(r['jobs'][0]['worker_id'],'a')
                self.assertEqual(r['registry_snapshot'][1]['availability'],'paused')
            with patch('omega_atlas_workers._now',return_value=61001):
                r=req('/api/workers/balance',params)
                self.assertEqual(r['recommended_count'],0)
                self.assertEqual(r['registry_snapshot'][0]['availability'],'stale')

    def test_catalogue(self):
        e=next(o['example'] for m in catalog()['modules'] for o in m['operations']
               if o['name']=='atlas_balance_round')
        r=run_plan([e])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')

import copy
import unittest
from omega_atlas_scheduler import atlas_schedule_round
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report


def job(key,operation='dot',priority=0,waiting=0):
    params = {'left':[1,2],'right':[3,4]} if operation=='dot' else {'coefficients':[1,2],'x':1}
    return {'id':key,'priority':priority,'waiting_ticks':waiting,
            'plan':[{'id':'stage','operation':operation,'parameters':params}]}


def worker(key,operations):
    return {'id':key,'protocol_version':1,'operations':operations,
            'credit_limit':128,'plan_bytes_limit':16384}


class AtlasSchedulingTests(unittest.TestCase):
    def test_augmenting_path(self):
        jobs = [job('high',priority=2),job('low','polynomial')]
        workers = [worker('a',['dot','polynomial']),worker('b',['dot'])]
        r = atlas_schedule_round(jobs,workers)
        self.assertEqual(r['recommended_count'],2)
        self.assertEqual([x['worker_id'] for x in r['jobs']],['b','a'])
        self.assertFalse(r['execution_performed'])

    def test_aging_priority_and_ties(self):
        jobs = [job('fresh',priority=2),job('old',waiting=20),
                job('z',priority=1),job('a',priority=1)]
        r = atlas_schedule_round(jobs,[worker('w',['dot'])])
        self.assertEqual(r['job_order'],['old','fresh','a','z'])
        self.assertEqual(r['jobs'][0]['worker_id'],'w')
        self.assertEqual(r['jobs'][1]['reason'],'capacity_allocated_to_other_jobs')

    def test_busy_and_unsupported(self):
        r = atlas_schedule_round([job('a'),job('b','polynomial')],
                                 [worker('w',['dot'])],['w'])
        self.assertEqual([x['reason'] for x in r['jobs']],
                         ['all_eligible_workers_busy','no_eligible_worker'])
        self.assertEqual(r['recommended_count'],0)
        self.assertEqual(atlas_schedule_round([job('a')],[])['deferred_count'],1)

    def test_determinism_and_no_mutation(self):
        jobs = [job('b'),job('a')]
        workers = [worker('b',['dot']),worker('a',['dot'])]
        original = copy.deepcopy((jobs,workers))
        a = atlas_schedule_round(jobs,workers)
        b = atlas_schedule_round(jobs[::-1],workers[::-1])
        self.assertEqual(a,b)
        self.assertEqual((jobs,workers),original)
        self.assertFalse(a['reservations_performed'])
        self.assertEqual(len({j['worker_id'] for j in a['jobs']}),2)

    def test_invalid(self):
        jobs = [job('a')]
        workers = [worker('w',['dot'])]
        for bad in ([],jobs*9,[job('a'),job('a')],[job('a',priority=True)],
                    [job('a',waiting=-1)]):
            with self.assertRaises(ValueError):
                atlas_schedule_round(bad,workers)
        with self.assertRaises(ValueError):
            atlas_schedule_round(jobs,workers,['missing'])
        with self.assertRaises(ValueError):
            atlas_schedule_round(jobs,workers,aging_interval=0)
        with self.assertRaises(ValueError):
            atlas_schedule_round(jobs,workers*2)

    def test_catalogue(self):
        e = next(o['example'] for m in catalog()['modules'] for o in m['operations']
                 if o['name']=='atlas_schedule_round')
        r = run_plan([e])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')

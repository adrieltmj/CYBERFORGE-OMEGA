import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from omega_scheduler import preview_schedule,run_parallel_plan,PARALLEL_SAFE
from omega_workbench import run_plan,verify_report
from omega_operations import OPERATIONS
from omega_resources import PlanBudgetError
from omega_cpu_policy import AdmissionPaused
from test_omega_release import running

PLAN=[
    dict(id='a',operation='describe',parameters=dict(values=[1,3])),
    dict(id='b',operation='dot',parameters=dict(left=[2,3],right=[4,5])),
    dict(id='c',operation='polynomial',parameters=dict(coefficients=[1,2],x={'$ref':'a','field':'mean'})),
    dict(id='d',operation='polynomial',parameters=dict(coefficients=[0,1],x={'$ref':'b','field':'dot'})),
]


class SchedulerTests(unittest.TestCase):
    def test_preview(self):
        with patch('omega_scheduler._worker_count',return_value=2):
            r=preview_schedule(PLAN,2)
        self.assertEqual([b['ids'] for b in r['batches']],[['a','b'],['c','d']])
        self.assertEqual(r['parallel_batches'],2)
        self.assertTrue(PARALLEL_SAFE<=set(OPERATIONS))
        self.assertEqual(preview_schedule(PLAN,1)['parallel_batches'],0)
        with self.assertRaises(ValueError): preview_schedule(PLAN,5)
        with self.assertRaises(PlanBudgetError): preview_schedule(PLAN,1,budget=1)

    def test_serial_barriers_and_credit_limit(self):
        plan=[dict(id='x',operation='describe',parameters=dict(values=[1,2])),
              dict(id='y',operation='matrix_product_parallel',parameters=dict(left=[[1]],right=[[2]],backend='python')),
              dict(id='z',operation='dot',parameters=dict(left=[1],right=[2]))]
        with patch('omega_scheduler._worker_count',return_value=4):
            batches=preview_schedule(plan,4)['batches']
        self.assertEqual([b['ids'] for b in batches],[['x'],['y'],['z']])
        p=[dict(id=str(i),operation='heat_volume',parameters=dict(initial=[0]*27,shape=[3,3,3])) for i in range(4)]
        with patch('omega_scheduler._worker_count',return_value=4):
            batches=preview_schedule(p,4)['batches']
        self.assertEqual([len(b['ids']) for b in batches],[3,1])
        self.assertTrue(all(b['credits']<=24 for b in batches))

    def test_critical_path_priority_and_stable_ties(self):
        p=[dict(id='short',operation='dot',parameters=dict(left=[1],right=[2])),
           dict(id='root',operation='describe',parameters=dict(values=[1,3])),
           dict(id='child',operation='polynomial',parameters=dict(coefficients=[0,1],x={'$ref':'root','field':'mean'}))]
        with patch('omega_scheduler._worker_count',return_value=1):
            r=preview_schedule(p,1)
            self.assertEqual([b['ids'] for b in r['batches']],[['root'],['short'],['child']])
            self.assertEqual(run_parallel_plan(p,1),run_plan(p))
    def test_pressure_after_last_batch(self):
        calls=[]
        def guard(workers):
            calls.append(workers)
            if len(calls)==2:raise AdmissionPaused('pressure')
        with self.assertRaises(AdmissionPaused):
            run_parallel_plan(PLAN[:1],1,admission_guard=guard)
    def test_dynamic_credit_guard(self):
        def guard(credits):
            self.assertEqual(credits,1)
            raise AdmissionPaused('credit limit')
        with patch('omega_scheduler._execute') as execute:
            with self.assertRaises(AdmissionPaused):
                run_parallel_plan(PLAN[:1],1,batch_guard=guard)
            execute.assert_not_called()
    def test_order_and_report_equivalence(self):
        expected=run_plan(PLAN)
        self.assertEqual(run_parallel_plan(PLAN,1),expected)
        # On desktop CI this exercises actual spawned Python processes.
        actual=run_parallel_plan(PLAN,2)
        self.assertEqual(actual,expected)
        self.assertTrue(verify_report(actual))

    def test_failed_dependency(self):
        p=[dict(id='bad',operation='dot',parameters=dict(left=[],right=[])),
           dict(id='independent',operation='describe',parameters=dict(values=[1,3])),
           dict(id='depends',operation='polynomial',parameters=dict(coefficients=[1,2],x={'$ref':'bad','field':'dot'}))]
        r=run_parallel_plan(p,2)
        self.assertEqual([v['status'] for v in r['report']['results']],['error','ok','error'])
        self.assertEqual(r,run_plan(p))

    def test_http_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            with running(Path(d)/'db') as req:
                preview=req('/api/plan/schedule',dict(plan=PLAN,workers=1))
                self.assertEqual(preview['parallel_batches'],0)
                self.assertEqual(req('/api/plans'),[])
                result=req('/api/plan/parallel',dict(plan=PLAN,workers=1))
                self.assertEqual(result,run_plan(PLAN))
                self.assertEqual(req('/api/plans'),[result])
                events=req('/api/events')['events']
                self.assertEqual(events[-1]['kind'],'plan_computed')

"""Admission policy tests with disposable databases and loopback HTTP."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from omega_control import ReportStore, create_server
from omega_persistent_tasks import PersistentTasks
from omega_resources import CREDITS, MAX_CREDITS, PlanBudgetError, estimate_validated, validate_budget
from omega_operations import OPERATIONS
from omega_workbench import run_plan
from test_omega_release import running

PLAN = [dict(id='a', operation='describe', parameters={'values':[1,3]}),
        dict(id='b', operation='polynomial', parameters={'coefficients':[1,2], 'x':{'$ref':'a','field':'mean'}})]


class ResourceTests(unittest.TestCase):
    def test_policy_complete(self):
        self.assertEqual(set(CREDITS), set(OPERATIONS))
        self.assertTrue(all(type(cost) is int and 1 <= cost <= MAX_CREDITS for cost in CREDITS.values()))
        costly = [dict(id=str(i), operation='ridge_select', parameters={}) for i in range(5)]
        self.assertTrue(estimate_validated(costly[:4])['admissible'])
        self.assertFalse(estimate_validated(costly)['admissible'])
        with patch('omega_workbench._run_validated_plan') as execute:
            with self.assertRaises(PlanBudgetError): run_plan(costly)
            execute.assert_not_called()
        for invalid in (0, 129, True, 1.5, '8'):
            with self.assertRaises(ValueError): validate_budget(invalid)
        with self.assertRaises(TypeError): CREDITS['describe']=9

    def test_admission_without_execution(self):
        with patch('omega_workbench._run_validated_plan') as execute:
            self.assertFalse(estimate_validated(PLAN, 2)['admissible'])
            with self.assertRaises(PlanBudgetError): run_plan(PLAN,budget=2)
            execute.assert_not_called()
        self.assertEqual(run_plan(PLAN,budget=3), run_plan(PLAN))

    def test_queue_recheck_preserves_task(self):
        with tempfile.TemporaryDirectory() as d:
            store=ReportStore(Path(d)/'db'); q=PersistentTasks(store)
            task=q.enqueue(PLAN)
            restricted=PersistentTasks(store,budget=2)
            with self.assertRaises(PlanBudgetError): restricted.enqueue(PLAN)
            with self.assertRaises(PlanBudgetError): restricted.run_next(store)
            self.assertEqual(restricted.snapshot()['pending'], [task])
            self.assertEqual(store.history('plan'), [])
            self.assertEqual(q.run_next(store)['state'], 'completed')

    def test_http_estimate_and_enforcement(self):
        with tempfile.TemporaryDirectory() as d, patch('test_omega_release.create_server', side_effect=lambda port,path:create_server(port,path,plan_budget=2)):
            with running(Path(d)/'db') as req:
                r=req('/api/plan/resources',PLAN)
                self.assertEqual((r['credits'],r['limit'],r['admissible']),(3,2,False))
                self.assertGreater(r['input_bytes'],0)
                for route in ('/api/plan','/api/jobs'):
                    with self.assertRaises(HTTPError) as ctx: req(route,PLAN)
                    self.assertEqual(ctx.exception.code,400)
                self.assertEqual(req('/api/events')['events'],[])
                self.assertEqual(req('/api/plans'),[])
                self.assertEqual(req('/api/jobs')['pending'],[])
                self.assertTrue(req('/api/plan/resources',PLAN[:1])['admissible'])
                self.assertEqual(req('/api/plan',PLAN[:1])['report']['results'][0]['status'],'ok')

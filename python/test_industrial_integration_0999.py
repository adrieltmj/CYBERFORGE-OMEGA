"""Cumulative integration tests for the registered scientific engines."""
import copy
import unittest
from omega_workbench import run_plan, verify_report
from omega_events import EventJournal
from omega_resources import PlanBudgetError


def block(key, operation, **parameters):
    return dict(id=key, operation=operation, parameters=parameters)


def ref(key, field, kind='scalar'):
    return {'$ref':key,'field':field,'kind':kind}


def scientific_plan():
    return [
        block('stats','describe',values=[1,2,3]),
        block('poly','polynomial_derivatives',coefficients=[0,0,1],x=ref('stats','mean')),
        block('motion','oscillator',mass=1,stiffness=1,position=ref('poly','value'),velocity=0,dt=.01,steps=100),
        block('heat','heat_grid',initial=[[0,0,0],[0,8,0],[0,0,0]],ratio=.125,steps=1),
        block('matrix','matrix_product',left=ref('heat','temperature_grid','matrix'),right=[[1,0,0],[0,1,0],[0,0,1]]),
        block('wave','wave_line',initial=[0,4,0],courant=.5,steps=1),
        block('diffusion','heat_diffusion',initial=ref('wave','displacement','vector'),ratio=.25,steps=1),
        block('batch','batch_statistics',samples=[[1,3],[2,4]],workers=1),
    ]


class IndustrialIntegrationTests(unittest.TestCase):
    def test_cross_engine_plan(self):
        import math
        plan=scientific_plan()
        original=copy.deepcopy(plan)
        envelope=run_plan(plan)
        self.assertTrue(verify_report(envelope))
        self.assertEqual(plan,original)
        records=envelope['report']['results']
        self.assertEqual([r['id'] for r in records],[b['id'] for b in plan])
        self.assertTrue(all(r['status']=='ok' for r in records))
        r={item['id']:item['result'] for item in records}
        self.assertEqual(r['poly']['value'],4.)
        self.assertAlmostEqual(r['motion']['position_m'],4*math.cos(1.),places=7)
        self.assertEqual(r['heat']['temperature_grid'],[[0.,0.,0.],[0.,4.,0.],[0.,0.,0.]])
        self.assertEqual(r['matrix']['values'],r['heat']['temperature_grid'])
        self.assertEqual(r['wave']['displacement'],[0.,3.,0.])
        self.assertEqual(r['diffusion']['temperature'],[0.,1.5,0.])
        self.assertEqual(r['batch']['results'],[{'mean':2.,'variance':1.},{'mean':3.,'variance':1.}])
        self.assertEqual(envelope,run_plan(plan))

    def test_event_journal_and_checksum(self):
        events=EventJournal()
        result=run_plan(scientific_plan(),events=events)
        items=events.snapshot()['events']
        self.assertEqual(len(items),18)
        self.assertEqual(items[0]['kind'],'plan_started')
        self.assertEqual(items[-1]['kind'],'plan_computed')
        self.assertEqual(items[-1]['errors'],0)
        self.assertTrue(verify_report(result))
        result['report']['results'][0]['result']['mean']=99.
        self.assertFalse(verify_report(result))

    def test_failed_dependency_isolated(self):
        plan=[
            block('bad','heat_diffusion',initial=[0,1,0],ratio=.9),
            block('dependent','heat_diffusion',initial=ref('bad','temperature','vector')),
            block('independent','describe',values=[2,4]),
        ]
        result=run_plan(plan)
        self.assertTrue(verify_report(result))
        self.assertEqual([r['status'] for r in result['report']['results']],['error','error','ok'])

    def test_budget_rejected_before_execution(self):
        events=EventJournal()
        with self.assertRaises(PlanBudgetError):
            run_plan(scientific_plan(),events=events,budget=1)
        self.assertEqual(events.snapshot()['events'],[])

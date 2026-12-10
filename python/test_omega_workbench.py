import math
import unittest
from omega_workbench import run_plan, verify_report, oscillator, polynomial


def item(key, op, **params):
    return dict(id=key, operation=op, parameters=params)


class WorkbenchTests(unittest.TestCase):
    def test_plan(self):
        p=[item('a','describe',values=[1,2,3]),item('b','dot',left=[1,2],right=[3,4])]
        r=run_plan(p)
        self.assertEqual(r['report']['results'][0]['result']['mean'],2)
        self.assertEqual(r['report']['results'][1]['result']['dot'],11)
        self.assertEqual(r,run_plan(p)); self.assertTrue(verify_report(r))

    def test_input_snapshot(self):
        p=[item('a','describe',values=[1])]; r=run_plan(p)
        p[0]['parameters']['values'][0]=9
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['plan'][0]['parameters']['values'],[1])

    def test_partial_failure(self):
        p=[item('a','dot',left=[1],right=[1,2]),item('b','describe',values=[2])]
        self.assertEqual([x['status'] for x in run_plan(p)['report']['results']],['error','ok'])

    def test_invalid_plan(self):
        for p in ([],[item('a','unknown')],[item('a','describe'),item('a','describe')],[item('a','describe')]*17):
            with self.assertRaises(ValueError): run_plan(p)

    def test_polynomial(self):
        self.assertEqual(polynomial([1,3,2],2),{'value':15.,'derivative':11.})

    def test_physics_reference(self):
        r=oscillator(1,1,1,0,.01,100)
        self.assertAlmostEqual(r['position_m'],math.cos(1),places=8)
        self.assertAlmostEqual(r['velocity_m_s'],-math.sin(1),places=8)
        self.assertLess(r['relative_energy_drift'],1e-8)

    def test_zero_energy(self):
        self.assertEqual(oscillator(1,1,0,0,.1,10)['relative_energy_drift'],0)

    def test_unstable_step(self):
        with self.assertRaises(ValueError): oscillator(1,1,1,0,.3,10)

    def test_metrics(self):
        r=run_plan([item('a','metrics',labels=[0,1],probabilities=[.1,.9])])
        self.assertEqual(r['report']['results'][0]['result']['accuracy'],1)

    def test_tamper(self):
        r=run_plan([item('a','describe',values=[1])]); r['report']['results'][0]['result']['mean']=9
        self.assertFalse(verify_report(r))

    def test_rehashed_invalid_structure(self):
        import hashlib
        from omega_workbench import canonical
        r = run_plan([item('a','describe',values=[1])])
        r['report']['results'][0]['id'] = 'different'
        r['sha256'] = hashlib.sha256(canonical(r['report']).encode()).hexdigest()
        self.assertFalse(verify_report(r))

    def test_limits(self):
        with self.assertRaises(ValueError): run_plan([item('a','describe',values=[float('nan')])])
        r=run_plan([item('a','describe',values=[0]*129)])
        self.assertEqual(r['report']['results'][0]['status'],'error')

import copy
import unittest
from omega_atlas_performance import atlas_performance_compare
from omega_catalog import catalog
from omega_workbench import run_plan,verify_report


def stage(key,parent=None):
    return {'id':key,'operation':'polynomial','parameters':{'coefficients':[1,2],
            'x':1 if parent is None else {'$ref':parent,'field':'value'}}}


class AtlasPerformanceTests(unittest.TestCase):
    def test_critical_first_improvement(self):
        r=atlas_performance_compare([stage('a'),stage('b'),stage('c')],
                                     {'a':1,'b':1,'c':10},slots=2)
        self.assertEqual([c['makespan_ticks'] for c in r['candidates']],[11,10])
        self.assertEqual(r['recommended_policy'],'critical_first')
        self.assertEqual(r['lower_bound_ticks'],10)
        self.assertTrue(r['modeled_optimum_certified'])
        self.assertFalse(r['measured_performance'])

    def test_chain_and_single_slot(self):
        nodes=[stage('c','b'),stage('a'),stage('b','a')]
        r=atlas_performance_compare(nodes,{'a':3,'b':4,'c':5},slots=1,transfer_ticks=100)
        self.assertEqual(r['serial_work_ticks'],12)
        self.assertEqual(r['critical_path_ticks_without_transfers'],12)
        for c in r['candidates']:
            self.assertEqual(c['makespan_ticks'],12)
            self.assertEqual(c['cross_slot_edges'],0)
            self.assertEqual(c['utilization'],1)

    def test_transfer_constraints(self):
        nodes=[stage('a'),stage('b'),stage('c','a')]
        r=atlas_performance_compare(nodes,{'a':2,'b':5,'c':4},slots=2,transfer_ticks=3)
        for c in r['candidates']:
            rows={x['id']:x for x in c['schedule']}
            a,b=rows['a'],rows['c']
            self.assertGreaterEqual(b['start_ticks'],a['finish_ticks']+(3 if a['slot']!=b['slot'] else 0))
            self.assertEqual(c['idle_slot_ticks'],2*c['makespan_ticks']-11)
            self.assertTrue(c['schedule_constraints_checked'])

    def test_serial_fallback(self):
        # Topological scheduling can reserve a slot far in the future.
        nodes=[stage('a'),stage('b'),stage('c','a'),stage('d','b')]
        r=atlas_performance_compare(nodes,{'a':2,'b':3,'c':7,'d':8},slots=2,transfer_ticks=100)
        self.assertLessEqual(r['recommended_makespan_ticks'],r['serial_work_ticks'])
        self.assertEqual(r['serial_baseline']['makespan_ticks'],20)

    def test_determinism_and_validation(self):
        nodes=[stage('b','a'),stage('a')]
        original=copy.deepcopy(nodes)
        a=atlas_performance_compare(nodes,{'a':1,'b':2})
        b=atlas_performance_compare(nodes[::-1],{'b':2,'a':1})
        self.assertEqual(a,b)
        self.assertEqual(nodes,original)
        for durations in ({'a':1},{'a':True,'b':2},{'a':0,'b':2},{'a':1,'b':1000001}):
            with self.assertRaises(ValueError):
                atlas_performance_compare(nodes,durations)
        for kwargs in ({'slots':0},{'slots':9},{'transfer_ticks':-1},{'transfer_ticks':True}):
            with self.assertRaises(ValueError):
                atlas_performance_compare(nodes,{'a':1,'b':2},**kwargs)
        with self.assertRaises(ValueError):
            atlas_performance_compare([stage('a','a')],{'a':1})

    def test_catalogue(self):
        e=next(o['example'] for m in catalog()['modules'] for o in m['operations']
               if o['name']=='atlas_performance_compare')
        r=run_plan([e])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')

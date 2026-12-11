import copy
import unittest
from omega_atlas_dag import atlas_dag_plan
from omega_catalog import catalog
from omega_workbench import run_plan,verify_report


def stage(key,operation='polynomial',parent=None):
    if operation=='dot':
        params={'left':[1,2],'right':[2,3]}
    else:
        params={'coefficients':[1,2],'x':1 if parent is None else
                {'$ref':parent,'field':'dot' if parent=='a' else 'value'}}
    return {'id':key,'operation':operation,'parameters':params}


class AtlasDAGTests(unittest.TestCase):
    def test_unordered_graph_and_critical_path(self):
        nodes=[stage('d',parent='b'),stage('c',parent='a'),stage('b',parent='a'),stage('a','dot')]
        r=atlas_dag_plan(nodes)
        self.assertEqual(r['topological_order'],['a','b','c','d'])
        self.assertEqual(r['waves'],[['a'],['b','c'],['d']])
        self.assertEqual(r['critical_path'],['a','b','d'])
        self.assertEqual(r['critical_path_credits'],5)
        self.assertEqual(r['total_credits'],7)
        self.assertEqual(r['critical_node_ids'],['a','b','d'])
        self.assertEqual(next(n for n in r['nodes'] if n['id']=='c')['slack_credits'],2)

    def test_order_invariance_and_detachment(self):
        nodes=[stage('b',parent='a'),stage('a','dot')]
        original=copy.deepcopy(nodes)
        a=atlas_dag_plan(nodes)
        self.assertEqual(a,atlas_dag_plan(nodes[::-1]))
        self.assertEqual(nodes,original)
        a['ordered_plan'][0]['parameters']['left'][0]=9
        self.assertEqual(nodes,original)

    def test_cycles_and_unknown_references(self):
        for nodes in ([stage('b',parent='b')],
                      [stage('b',parent='c'),stage('c',parent='b')],
                      [stage('b',parent='missing')],
                      [stage('a','dot'),stage('a','dot')]):
            with self.assertRaises(ValueError):
                atlas_dag_plan(nodes)

    def test_multiple_parents_and_disconnected(self):
        a=stage('a','dot')
        b=stage('b','dot')
        c={'id':'c','operation':'polynomial','parameters':{
            'coefficients':{'$ref':'b','field':'vector','kind':'vector'},
            'x':{'$ref':'a','field':'dot'}}}
        r=atlas_dag_plan([c,b,a,stage('z')])
        self.assertEqual(r['waves'],[['a','b','z'],['c']])
        self.assertEqual(r['critical_path'],['a','c'])
        self.assertEqual(r['critical_node_ids'],['a','b','c'])
        self.assertEqual(r['roots'],['a','b','z'])
        self.assertEqual(r['leaves'],['c','z'])

    def test_compiled_plan_executes_locally(self):
        r=atlas_dag_plan([stage('b',parent='a'),stage('a','dot')])
        self.assertFalse(r['execution_performed'])
        report=run_plan(r['ordered_plan'])
        self.assertTrue(verify_report(report))
        self.assertEqual([x['status'] for x in report['report']['results']],['ok','ok'])

    def test_budget_and_scope(self):
        for nodes in ([],[stage(str(i)) for i in range(17)],
                      [{'id':'x','operation':'atlas_dag_plan','parameters':{'nodes':[]}}],
                      [{'id':'x','operation':'describe','parameters':{'values':[1]*9000}}]):
            with self.assertRaises(ValueError):
                atlas_dag_plan(nodes)
        with self.assertRaises(ValueError):
            atlas_dag_plan([{'id':str(i),'operation':'poisson_grid','parameters':{'boundary':[[0,0,0],[0,0,0],[0,0,0]],'source':[[0,0,0],[0,1,0],[0,0,0]]}} for i in range(5)])

    def test_catalogue(self):
        e=next(o['example'] for m in catalog()['modules'] for o in m['operations']
               if o['name']=='atlas_dag_plan')
        r=run_plan([e])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')

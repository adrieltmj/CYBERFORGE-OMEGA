import copy
import unittest
from unittest.mock import Mock
from omega_cpu_policy import AdmissionPaused
from omega_genesis_counterexample import prepare_search,run_search

def example():
    return dict(model=dict(title='Reciprocal',variables=[dict(name='x',lower=-1,upper=1,unit='1')],
                           parameters=[],equations=[dict(name='y',expr=['div',['const',1],['var','x']],unit='1')],outputs=['y']),
                hypothesis_id=None,axes=[dict(name='x',samples=4)],fixed={},
                property=dict(output='y',lower=-2,upper=2,require_defined=True))

def run(s,**kw):
    p=prepare_search(s)
    return run_search(s,p['search_sha256'],True,**kw)

class CounterexampleTests(unittest.TestCase):
    def test_zero_and_exact_violations(self):
        s=example();p=prepare_search(s)
        self.assertEqual(p['point_count'],5)
        self.assertFalse(p['executed'])
        self.assertEqual(p['search_sha256'],prepare_search(s)['search_sha256'])
        r=run(s)
        self.assertEqual(r['conclusion'],'counterexample_found')
        self.assertEqual(len(r['witness_indices']),3)
        self.assertEqual(r['rows'][2]['status'],'division_by_zero')
        self.assertEqual(r['rows'][1]['value'],'-3')
        self.assertFalse(r['proof_of_universal_property'])
    def test_optional_definedness(self):
        s=example();s['property'].update(lower=-4,upper=4,require_defined=False)
        r=run(s)
        self.assertEqual(r['witness_indices'],[])
        self.assertEqual(r['conclusion'],'search_incomplete')
    def test_no_universal_proof(self):
        s=example();s['model']['equations'][0]['expr']=['mul',['var','x'],['var','x']]
        r=run(s)
        self.assertEqual(r['conclusion'],'none_found_on_sampled_grid')
        self.assertFalse(r['proof_of_universal_property'])
    def test_pause_preserves_rows(self):
        r=run(example(),admit=Mock(side_effect=[None,AdmissionPaused('pressure')]))
        self.assertTrue(r['resource_paused'])
        self.assertEqual(r['attempted'],1)
        self.assertEqual(r['conclusion'],'search_incomplete')
    def test_consent_and_binding(self):
        s=example();p=prepare_search(s);gate=Mock()
        with self.assertRaises(ValueError):run_search(s,p['search_sha256'],False,admit=gate)
        s['property']['upper']=3
        with self.assertRaises(ValueError):run_search(s,p['search_sha256'],True,admit=gate)
        gate.assert_not_called()
    def test_budget_is_not_witness(self):
        s=example();s['model']['parameters']=[dict(name='big',value='1'+'0'*100,unit='1')]
        s['model']['equations'][0]['expr']=['pow',['var','big'],8]
        r=run(s)
        self.assertEqual(r['conclusion'],'search_incomplete')
        self.assertTrue(all(x['status']=='arithmetic_budget_exceeded' for x in r['rows']))
    def test_grid_and_units_validation(self):
        s=example();s['model']['equations'][0]['unit']='N'
        with self.assertRaises(ValueError):prepare_search(s)
        s=example();s['model']['variables'].append(dict(name='z',lower=-1,upper=1,unit='1'))
        s['axes']=[dict(name='x',samples=9),dict(name='z',samples=9)]
        with self.assertRaises(ValueError):prepare_search(s)
        s=example();s['axes'][0]['samples']=True
        with self.assertRaises(ValueError):prepare_search(s)

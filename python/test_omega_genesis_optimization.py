import unittest
from unittest.mock import Mock
from omega_cpu_policy import AdmissionPaused
from omega_genesis_optimization import prepare_optimization,run_optimization

def example():
    model=dict(title='Force',variables=[dict(name='a',lower=0,upper=10,unit='m/s^2')],
               parameters=[dict(name='m',value=1,unit='kg')],
               equations=[dict(name='F',expr=['mul',['var','m'],['var','a']],unit='N')],outputs=['F'])
    return dict(model=model,hypothesis_id=None,output='F',parameters=[dict(name='m',levels=[1,2,3,4])],
                fit=[dict(inputs=dict(a=1),target=3),dict(inputs=dict(a=2),target=6)],
                validation=[dict(inputs=dict(a=3),target=9),dict(inputs=dict(a=4),target=12)])

def run(s,**kwargs):
    p=prepare_optimization(s)
    return run_optimization(s,p['optimization_sha256'],True,**kwargs)

class OptimizationTests(unittest.TestCase):
    def test_exact_fit_and_validation(self):
        s=example();p=prepare_optimization(s);r=run(s)
        self.assertEqual(p['maximum_evaluations'],14)
        self.assertEqual(r['selected_model']['parameters'][0]['value'],'3')
        self.assertEqual(r['selected_validation']['mse'],'0')
        self.assertEqual(r['baseline_validation']['mse'],'50')
        self.assertEqual(r['validation_comparison'],'lower')
        self.assertFalse(r['global_optimum_proven'])
        self.assertEqual(r,run(s))
    def test_holdout_does_not_select(self):
        s=example()
        for row in s['validation']:row['target']=row['inputs']['a']
        r=run(s)
        self.assertEqual(r['selected_model']['parameters'][0]['value'],'3')
        self.assertEqual(r['validation_comparison'],'higher')
        self.assertFalse(r['validation_used_for_selection'])
    def test_disjoint_inputs_and_units(self):
        s=example();s['validation'][0]['inputs']['a']='1/1'
        with self.assertRaises(ValueError):prepare_optimization(s)
        s=example();s['model']['equations'][0]['unit']='J'
        with self.assertRaises(ValueError):prepare_optimization(s)
        s=example();s['parameters'][0]['levels']=[1,'1/1']
        with self.assertRaises(ValueError):prepare_optimization(s)
    def test_consent_and_binding(self):
        s=example();p=prepare_optimization(s);gate=Mock()
        with self.assertRaises(ValueError):run_optimization(s,p['optimization_sha256'],False,admit=gate)
        s['fit'][0]['target']=4
        with self.assertRaises(ValueError):run_optimization(s,p['optimization_sha256'],True,admit=gate)
        gate.assert_not_called()
    def test_pause_does_not_select_partial_grid(self):
        r=run(example(),admit=Mock(side_effect=[None,AdmissionPaused('pressure')]))
        self.assertTrue(r['resource_paused'])
        self.assertIsNone(r['selected_model'])
        self.assertEqual(r['evaluations'],1)
    def test_singular_candidate_excluded(self):
        s=example();s['model']['equations'][0]['expr']=['div',['var','a'],['var','m']]
        s['model']['equations'][0]['unit']='m/s^2/kg'
        s['parameters'][0]['levels']=[0,1,2]
        r=run(s)
        self.assertEqual(r['candidate_scores'][0]['status'],'division_by_zero')
        self.assertIsNone(r['candidate_scores'][0]['mse'])
        self.assertIsNotNone(r['selected_model'])
    def test_sensitivity_and_tie(self):
        s=example();s['model']['parameters'].append(dict(name='unused',value=1,unit='1'))
        s['parameters'].append(dict(name='unused',levels=[1,2]))
        r=run(s)
        self.assertEqual(r['selected_model']['parameters'][1]['value'],'1')
        self.assertEqual(len(r['sensitivity']),2)
        self.assertEqual(len(r['sensitivity'][1]['levels']),2)
        self.assertTrue(r['grid_completed'])

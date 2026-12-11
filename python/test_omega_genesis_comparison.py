import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from omega_control import create_server
from omega_cpu_policy import AdmissionPaused
from omega_genesis_experiment import prepare_design
from omega_genesis_simulation import simulate
from omega_genesis_comparison import compare_simulations,compare_retained
from test_omega_genesis_simulation import example

def competing():
    a=example();b=copy.deepcopy(a)
    b['title']='Alternative';b['model']['title']='Twice force'
    b['model']['equations'][0]['expr']=['mul',['const',2],b['model']['equations'][0]['expr']]
    return a,b

def results():
    return [simulate(prepare_design(d),True) for d in competing()]

class ComparisonTests(unittest.TestCase):
    def test_exact_matched_comparison(self):
        a,b=results();r=compare_simulations([a,b])
        self.assertEqual([m['assessment'] for m in r['models']],['numerically_compatible','numerically_incompatible'])
        self.assertEqual(r['pairs'][0]['criteria'][0]['delta_second_minus_first'],'5')
        self.assertEqual(r['pairs'][0]['criteria'][0]['declared_intervals'],'disjoint')
        self.assertTrue(r['all_complete'])
        self.assertIsNone(r['selected_model'])
        self.assertFalse(r['empirical_validation'])
        self.assertFalse(r['executed'])
        self.assertEqual(r,compare_simulations([a,b]))
    def test_unmatched_criteria_or_conditions(self):
        a,b=competing()
        for field in ('seed','criteria','factors'):
            c=copy.deepcopy(b)
            if field=='seed':c[field]=43
            elif field=='criteria':c[field][0]['upper']=6
            else:c[field][0]['levels']=[1,3]
            with self.subTest(field=field),self.assertRaises(ValueError):
                compare_simulations([simulate(prepare_design(a),True),simulate(prepare_design(c),True)])
    def test_duplicate_or_renamed_model(self):
        a=example();r=simulate(prepare_design(a),True)
        with self.assertRaises(ValueError):compare_simulations([r,r])
        a['title']='Renamed protocol';a['model']['title']='Renamed model'
        with self.assertRaises(ValueError):compare_simulations([r,simulate(prepare_design(a),True)])
    def test_partial_has_no_pair_difference(self):
        a,b=competing()
        r=compare_simulations([simulate(prepare_design(a),True),
                simulate(prepare_design(b),True,admit=Mock(side_effect=AdmissionPaused('pressure')))])
        self.assertFalse(r['all_complete'])
        self.assertIsNone(r['pairs'][0]['criteria'][0]['delta_second_minus_first'])
        self.assertEqual(r['pairs'][0]['criteria'][0]['declared_intervals'],'unavailable')
    def test_reject_corrupt_record(self):
        r=results();r[0]['rows'][0]['outputs']['F']='999'
        with self.assertRaises(ValueError):compare_simulations(r)
    def test_units_are_not_inferred(self):
        a,b=competing();b['model']['equations'][0]['unit']='kg*m/s^2'
        with self.assertRaises(ValueError):compare_simulations([simulate(prepare_design(a),True),simulate(prepare_design(b),True)])
    def test_retained_only_and_no_new_runs(self):
        with tempfile.TemporaryDirectory() as tmp,create_server(0,Path(tmp)/'db') as server:
            tuner=Mock();tuner.snapshot.return_value={'limits':{'workers':1}}
            keys=[]
            for d in competing():
                p=prepare_design(d);server.genesis_experiments.register(d,p['id'],True)
                r=server.genesis_simulations.run(server.genesis_experiments,tuner,p['id'],True)
                keys.append(r['record']['sha256'])
            self.assertEqual(compare_retained(server.genesis_simulations,keys)['pairs'][0]['criteria'][0]['delta_second_minus_first'],'5')
            with self.assertRaises(ValueError):compare_retained(server.genesis_simulations,[keys[0],'a'*64])
            with self.assertRaises(ValueError):compare_retained(server.genesis_simulations,keys*3)

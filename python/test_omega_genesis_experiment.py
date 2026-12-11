import copy
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from omega_control import create_server
from omega_backup import verify_database
from omega_genesis_experiment import prepare_design,parse_design,ExperimentStore
from omega_workbench import canonical

def example():
    model=dict(title='Force',variables=[dict(name='a',lower=0,upper=10,unit='m/s^2'),
                                       dict(name='m',lower=1,upper=5,unit='kg')],
               parameters=[],equations=[dict(name='F',expr=['mul',['var','m'],['var','a']],unit='N')],
               outputs=['F'])
    return dict(title='Force factorial',hypothesis_id=None,model=model,
                factors=[dict(name='a',levels=[1,2]),dict(name='m',levels=[1,3])],
                fixed={},outputs=['F'],repetitions=2,seed=42,
                criteria=[dict(condition_id='c3',output='F',kind='difference_from_reference',
                               lower=5,upper=5,absolute_uncertainty=0)])

class ExperimentTests(unittest.TestCase):
    def test_factorial_and_reproducibility(self):
        d=example()
        p=prepare_design(d)
        self.assertEqual(p['run_count'],8)
        self.assertEqual(p['reference_id'],'c0')
        self.assertEqual(p['conditions'][0]['inputs'],{'a':'1','m':'1'})
        self.assertEqual(p['conditions'][3]['inputs'],{'a':'2','m':'3'})
        self.assertEqual(p['id'],prepare_design(p['design'])['id'])
        self.assertEqual(p['schedule'],prepare_design(d)['schedule'])
        self.assertFalse(p['executed'])
        self.assertFalse(p['observations_collected'])
    def test_fixed_values(self):
        d=example();d['factors']=d['factors'][:1];d['fixed']={'m':'3/2'}
        d['criteria'][0]['condition_id']='c1'
        self.assertEqual(prepare_design(d)['conditions'][1]['inputs'],{'a':'2','m':'3/2'})
        d['fixed']={}
        with self.assertRaises(ValueError):prepare_design(d)
    def test_invalid_factors_and_budget(self):
        for levels in ([1,'1/1'],[1,11],[1]):
            d=example();d['factors'][0]['levels']=levels
            with self.assertRaises(ValueError):prepare_design(d)
        d=example();d['factors'][0]['levels']=[1,2,3,4];d['factors'][1]['levels']=[1,2,3,4];d['repetitions']=3
        with self.assertRaises(ValueError):prepare_design(d)
    def test_dimensions_and_criteria(self):
        d=example();d['model']['equations'][0]['unit']='J'
        with self.assertRaises(ValueError):prepare_design(d)
        for changes in (dict(absolute_uncertainty=-1),dict(lower=6),dict(condition_id='c9'),dict(condition_id='c0')):
            d=example();d['criteria'][0].update(changes)
            with self.assertRaises(ValueError):prepare_design(d)
    def test_strict_parser(self):
        self.assertEqual(parse_design(canonical(example())),example())
        for text in ('{"x":1,"x":2}','[NaN]','[1e999]'):
            with self.assertRaises(ValueError):parse_design(text)
    def test_persistence_and_backup(self):
        with tempfile.TemporaryDirectory() as tmp,create_server(0,Path(tmp)/'db') as server:
            d=example();p=prepare_design(d);s=server.genesis_experiments
            with self.assertRaises(ValueError):s.register(d,p['id'],False)
            altered=copy.deepcopy(d);altered['seed']=43
            with self.assertRaises(ValueError):s.register(altered,p['id'],True)
            s.register(d,p['id'],True)
            self.assertTrue(s.register(d,p['id'],True)['duplicate'])
            self.assertEqual(ExperimentStore(server.store).get(p['id'])['schedule'],p['schedule'])
            verify_database(Path(tmp)/'db')
            with closing(server.store.connect()) as db,db:
                db.execute('UPDATE omega_genesis_design SET payload=? WHERE id=?',('{}',p['id']))
            with self.assertRaises(ValueError):verify_database(Path(tmp)/'db')
    def test_capacity_link_and_removal(self):
        with tempfile.TemporaryDirectory() as tmp,create_server(0,Path(tmp)/'db') as server:
            s=server.genesis_experiments;d=example();d['hypothesis_id']='a'*64
            with self.assertRaises(ValueError):s.register(d,prepare_design(d)['id'],True)
            d=example()
            with patch('omega_genesis_experiment.LIMIT',1):
                p=prepare_design(d);s.register(d,p['id'],True)
                d['title']='Second';q=prepare_design(d)
                with self.assertRaises(ValueError):s.register(d,q['id'],True)
                with self.assertRaises(ValueError):s.remove(p['id'],False)
                s.remove(p['id'],True);s.register(d,q['id'],True)
                self.assertEqual(s.history()['records'][0]['id'],q['id'])

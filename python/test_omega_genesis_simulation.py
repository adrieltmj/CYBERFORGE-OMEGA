import copy
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import Mock
from omega_control import create_server
from omega_backup import verify_database
from omega_cpu_policy import AdmissionPaused
from omega_genesis_experiment import prepare_design
from omega_genesis_simulation import simulate,validate_simulation
from omega_genesis import _hash

def example(lower=5,upper=5,u=0):
    model=dict(title='Force',variables=[dict(name='a',lower=0,upper=10,unit='m/s^2'),
                                       dict(name='m',lower=1,upper=5,unit='kg')],
               parameters=[],equations=[dict(name='F',expr=['mul',['var','m'],['var','a']],unit='N')],outputs=['F'])
    return dict(title='Force factorial',hypothesis_id=None,model=model,
                factors=[dict(name='a',levels=[1,2]),dict(name='m',levels=[1,3])],fixed={},
                outputs=['F'],repetitions=2,seed=42,
                criteria=[dict(condition_id='c3',output='F',kind='difference_from_reference',
                               lower=lower,upper=upper,absolute_uncertainty=u)])

class SimulationTests(unittest.TestCase):
    def test_exact_runs_and_contrast(self):
        p=prepare_design(example());r=simulate(p,True)
        self.assertEqual(r['summary']['successful_runs'],8)
        self.assertEqual(r['summary']['criteria'][0]['simulated_value'],'5')
        self.assertEqual(r['summary']['assessment'],'numerically_compatible')
        self.assertEqual(r['independent_observations'],0)
        self.assertFalse(r['empirical_validation'])
        self.assertEqual(r,simulate(p,True))
        validate_simulation(r)
    def test_uncertainty_and_incompatibility(self):
        for lo,hi,u,status in [(7,8,1,'numerically_incompatible'),(5,6,1,'inconclusive'),(4,6,1,'numerically_compatible')]:
            r=simulate(prepare_design(example(lo,hi,u)),True)
            self.assertEqual(r['summary']['assessment'],status)
    def test_pause_and_undefined(self):
        p=prepare_design(example())
        gate=Mock(side_effect=[None,AdmissionPaused('pressure')])
        r=simulate(p,True,admit=gate)
        self.assertTrue(r['resource_paused'])
        self.assertEqual(r['summary']['successful_runs'],1)
        self.assertEqual(r['summary']['assessment'],'inconclusive')
        self.assertEqual(gate.call_count,2)
        validate_simulation(r)
        d=example()
        d['model']['equations'][0]['expr']=['div',['var','m'],['sub',['var','a'],['var','a']]]
        d['model']['equations'][0]['unit']='kg*s^2/m'
        r=simulate(prepare_design(d),True)
        self.assertEqual(r['summary']['successful_runs'],0)
        self.assertEqual(r['summary']['assessment'],'inconclusive')
    def test_consent_and_protocol_binding(self):
        p=prepare_design(example());gate=Mock()
        with self.assertRaises(ValueError):simulate(p,False,admit=gate)
        p['schedule'][0]['inputs']['a']='9'
        with self.assertRaises(ValueError):simulate(p,True,admit=gate)
        gate.assert_not_called()
    def test_summary_integrity(self):
        r=simulate(prepare_design(example()),True)
        bad=copy.deepcopy(r);bad['summary']['assessment']='numerically_incompatible'
        bad.pop('sha256');bad['sha256']=_hash(bad)
        with self.assertRaises(ValueError):validate_simulation(bad)
    def test_registered_execution_archive(self):
        with tempfile.TemporaryDirectory() as tmp,create_server(0,Path(tmp)/'db') as server:
            d=example();p=prepare_design(d);s=server.genesis_simulations
            tuner=Mock();tuner.snapshot.return_value={'limits':{'workers':1}}
            with self.assertRaises(ValueError):s.run(server.genesis_experiments,tuner,p['id'],True)
            server.genesis_experiments.register(d,p['id'],True)
            r=s.run(server.genesis_experiments,tuner,p['id'],True)
            self.assertTrue(r['saved'])
            key=r['record']['sha256']
            self.assertTrue(s.run(server.genesis_experiments,tuner,p['id'],True)['duplicate'])
            self.assertEqual(s.get(key),r['record'])
            server.genesis_experiments.remove(p['id'],True)
            self.assertEqual(s.get(key),r['record'])
            verify_database(Path(tmp)/'db')
            with closing(server.store.connect()) as db,db:
                db.execute('UPDATE omega_genesis_simulation SET payload=? WHERE id=?',('{}',key))
            with self.assertRaises(ValueError):verify_database(Path(tmp)/'db')
            s.remove(key,True);self.assertEqual(s.history()['records'],[])

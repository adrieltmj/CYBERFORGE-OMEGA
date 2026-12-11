import math
import unittest
from omega_quantum import stationary_schrodinger_1d, quantum_evolution_1d
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report


class QuantumTests(unittest.TestCase):
    def test_discrete_well(self):
        r = stationary_schrodinger_1d([0,0,0],states=3)
        for k,e in enumerate(r['energies'],1):
            self.assertAlmostEqual(e,1-math.cos(k*math.pi/4),places=12)
        for p,expected in zip(r['probability_masses'][0],[.25,.5,.25]):
            self.assertAlmostEqual(p,expected,places=12)
        self.assertLess(r['max_normalization_error'],1e-12)

    def test_potential_shift(self):
        a = stationary_schrodinger_1d([0,0,0],states=3)
        b = stationary_schrodinger_1d([3,3,3],states=3)
        for x,y in zip(a['energies'],b['energies']):
            self.assertAlmostEqual(y-x,3,places=12)

    def test_two_node_evolution(self):
        r = quantum_evolution_1d([0,0],[1,0],dt=.1,steps=10,sample_every=3)
        self.assertAlmostEqual(r['probability_masses'][0],math.cos(.5)**2,places=12)
        self.assertAlmostEqual(r['probability_masses'][1],math.sin(.5)**2,places=12)
        self.assertEqual(len(r['trajectory']),5)
        self.assertAlmostEqual(r['trajectory'][-1]['time'],1)
        self.assertLess(r['max_sampled_norm_error'],1e-12)
        self.assertLess(r['max_sampled_energy_drift'],1e-12)

    def test_eigenstate_and_complex_input(self):
        r = quantum_evolution_1d([0,0],[0,0],[2,2],steps=20)
        self.assertAlmostEqual(r['initial_input_norm'],math.sqrt(8))
        for sample in r['trajectory']:
            for p in sample['probability_masses']:
                self.assertAlmostEqual(p,.5,places=12)
        self.assertAlmostEqual(r['initial_energy'],.5,places=12)

    def test_invalid_and_budget(self):
        for args in (([0,0],[0,0]),([0,0],[1]),([0,float('nan')],[1,0])):
            with self.assertRaises(ValueError):
                quantum_evolution_1d(*args)
        for kw in ({'steps':513},{'sample_every':1},{'dt':True},{'spacing':0}):
            with self.assertRaises(ValueError):
                quantum_evolution_1d([0,0],[1,0],**kw)
        with self.assertRaises(ValueError):
            stationary_schrodinger_1d([0]*17)
        with self.assertRaises(ValueError):
            quantum_evolution_1d([1000,1000],[1,0],dt=10,steps=512)

    def test_catalogue_and_report(self):
        names = {'stationary_schrodinger_1d','quantum_evolution_1d'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations']
                    if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples},names)
        for example in examples:
            r = run_plan([example],budget=CREDITS[example['operation']])
            self.assertTrue(verify_report(r))
            self.assertEqual(r['report']['results'][0]['status'],'ok')

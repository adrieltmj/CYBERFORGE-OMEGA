import math
import unittest
from omega_mechanics import nonlinear_pendulum, coupled_spring_chain
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report


class MechanicsTests(unittest.TestCase):
    def test_equilibrium(self):
        r = nonlinear_pendulum(1,1,0,steps=20)
        self.assertEqual(r['angle_rad'],0)
        self.assertEqual(r['max_absolute_energy_drift_j'],0)
        self.assertIsNone(r['max_relative_energy_drift'])

    def test_pendulum_reversibility_and_energy(self):
        r = nonlinear_pendulum(1,2,.7,dt=.005,steps=200)
        self.assertLess(r['max_relative_energy_drift'],.001)
        back = nonlinear_pendulum(1,2,r['angle_rad'],-r['angular_velocity_rad_s'],
                                  dt=.005,steps=200)
        self.assertAlmostEqual(back['angle_rad'],.7,places=10)
        self.assertAlmostEqual(back['angular_velocity_rad_s'],0,places=10)

    def test_free_mass(self):
        r = coupled_spring_chain([2],[0,0],[1],[3],dt=.1,steps=10,sample_every=3)
        self.assertAlmostEqual(r['position'][0],4)
        self.assertEqual(r['velocity'],[3])
        self.assertEqual(r['final_energy_j'],9)
        self.assertEqual(r['trajectory'][-1]['time_s'],1)
        self.assertEqual(len(r['trajectory']),5)

    def test_antisymmetric_mode(self):
        # Two equal masses, three equal springs: antisymmetric mode omega=sqrt(3).
        r = coupled_spring_chain([1,1],[1,1,1],[1,-1],[0,0],
                                 dt=.005,steps=200)
        self.assertAlmostEqual(r['position'][0],math.cos(math.sqrt(3)),places=4)
        self.assertAlmostEqual(r['position'][0],-r['position'][1],places=12)
        self.assertLess(r['max_relative_energy_drift'],.001)

    def test_invalid(self):
        for kw in ({'length':0},{'mass':True},{'angle':float('nan')},
                   {'dt':1},{'steps':4097},{'steps':100,'sample_every':1}):
            args = dict(length=1,mass=1,angle=.5)
            args.update(kw)
            with self.assertRaises(ValueError):
                nonlinear_pendulum(**args)
        with self.assertRaises(ValueError):
            coupled_spring_chain([1,1],[1,1],[0,0],[0,0])
        with self.assertRaises(ValueError):
            coupled_spring_chain([1],[1,-1],[0],[0])

    def test_workbench(self):
        names = {'nonlinear_pendulum','coupled_spring_chain'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations']
                    if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples},names)
        for example in examples:
            r = run_plan([example],budget=CREDITS[example['operation']])
            self.assertTrue(verify_report(r))
            self.assertEqual(r['report']['results'][0]['status'],'ok')

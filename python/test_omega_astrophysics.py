import math
import unittest
from omega_astrophysics import orbital_elements, gravity_nbody
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report


class AstrophysicsTests(unittest.TestCase):
    def test_circular_orbit(self):
        r = orbital_elements([1,0,0],[0,1,0])
        self.assertAlmostEqual(r['eccentricity'],0)
        self.assertAlmostEqual(r['semimajor_axis'],1)
        self.assertAlmostEqual(r['period'],2*math.pi)
        self.assertEqual(r['orbit_type'],'elliptic')

    def test_escape_and_radial(self):
        r = orbital_elements([1,0,0],[0,math.sqrt(2),0])
        self.assertEqual(r['orbit_type'],'near_parabolic')
        self.assertIsNone(r['semimajor_axis'])
        r = orbital_elements([1,0,0],[0,2,0])
        self.assertEqual(r['orbit_type'],'hyperbolic')
        self.assertIsNone(r['period'])
        self.assertTrue(orbital_elements([1,0,0],[0,0,0])['radial_degenerate'])

    def test_equal_mass_circular_binary(self):
        speed = math.sqrt(.5)
        r = gravity_nbody([1,1],[[-.5,0,0],[.5,0,0]],
                          [[0,-speed,0],[0,speed,0]],dt=.005,steps=200)
        self.assertAlmostEqual(r['positions'][1][0],.5*math.cos(math.sqrt(2)),places=4)
        self.assertAlmostEqual(r['positions'][1][1],.5*math.sin(math.sqrt(2)),places=4)
        self.assertLess(r['scaled_energy_drift'],1e-5)
        self.assertLess(r['max_momentum_drift'],1e-12)
        self.assertLess(r['max_angular_momentum_drift'],1e-12)
        self.assertEqual(r['pair_force_evaluations'],201)

    def test_translation_invariance(self):
        a = gravity_nbody([1,1],[[-1,0,0],[1,0,0]],[[0,-.3,0],[0,.3,0]],steps=20)
        b = gravity_nbody([1,1],[[2,4,5],[4,4,5]],[[0,-.3,0],[0,.3,0]],steps=20)
        for x,y in zip(a['positions'],b['positions']):
            for u,v,d in zip(x,y,[3,4,5]):
                self.assertAlmostEqual(v-u,d,places=11)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            orbital_elements([0,0,0],[1,0,0])
        with self.assertRaises(ValueError):
            gravity_nbody([1,1],[[0,0,0],[0,0,0]],[[0,0,0]]*2)
        args = ([1,1],[[0,0,0],[1,0,0]],[[0,0,0]]*2)
        for kw in ({'dt':1},{'dt':True},{'steps':4097},{'steps':100,'sample_every':1}):
            with self.assertRaises(ValueError):
                gravity_nbody(*args,**kw)

    def test_catalogue_and_report(self):
        names = {'orbital_elements','gravity_nbody'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations']
                    if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples},names)
        for example in examples:
            r = run_plan([example],budget=CREDITS[example['operation']])
            self.assertTrue(verify_report(r))
            self.assertEqual(r['report']['results'][0]['status'],'ok')

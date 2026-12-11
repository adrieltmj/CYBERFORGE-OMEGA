import math
import unittest
from omega_physics import gravity_nbody,heat_volume,coupled_oscillators
from omega_workbench import run_plan,verify_report


class PhysicsTests(unittest.TestCase):
    def test_softened_circular_binary(self):
        speed=math.sqrt(.5/(1+.5**2)**1.5)
        r=gravity_nbody([1,1],[[-.5,0,0],[.5,0,0]],[[0,-speed,0],[0,speed,0]],
                         .01,1024,softening=.5,sample_every=16)
        self.assertEqual(r['bodies'],2)
        self.assertEqual(len(r['trajectory']),65)
        self.assertLess(r['momentum_drift'],1e-12)
        self.assertLess(r['max_relative_energy_drift'],1e-4)
        self.assertAlmostEqual(math.dist(*r['positions']),1.,places=3)

    def test_diffusion_single_interior(self):
        initial=[0]*13+[100]+[0]*13
        r=heat_volume(initial,[3,3,3],ratio=.1,steps=5)
        self.assertAlmostEqual(r['temperature'][13],100*.4**5,places=12)
        self.assertAlmostEqual(r['central_slice'][1][1],r['temperature'][13])
        self.assertEqual(sum(v!=0 for v in r['temperature']),1)
        self.assertEqual(initial[13],100)

    def test_diffusion_constant_and_volume(self):
        r=heat_volume([7]*1728,[12,12,12],ratio=.125,steps=2)
        self.assertEqual(r['temperature'],[7.]*1728)
        self.assertEqual(len(r['central_slice']),12)

    def test_spring_analytic(self):
        r=coupled_oscillators([1,1],[2],[-.5,.5],[0,0],.005,512,sample_every=8)
        self.assertAlmostEqual(r['positions'][0],-.5*math.cos(2*512*.005),places=4)
        self.assertAlmostEqual(sum(r['positions']),0.,places=12)
        self.assertLess(r['momentum_drift'],1e-12)
        self.assertLess(r['max_relative_energy_drift'],1e-4)

    def test_reject_invalid_configs(self):
        with self.assertRaises(ValueError):
            heat_volume([0]*27,[3,3,3],ratio=.2)
        with self.assertRaises(ValueError):
            gravity_nbody([1,1],[[0,0,0],[1,0,0]],[[0,0,0],[0,0,0]],1.,32,softening=.01)
        with self.assertRaises(ValueError):
            coupled_oscillators([1,1],[2],[0,1],[0,0],1.,32)
        with self.assertRaises(ValueError):
            coupled_oscillators([1,1],[2],[0,1],[0,0],.01,1024,sample_every=1)
        with self.assertRaises(ValueError):
            heat_volume([0]*1728,[12,12,12],steps=512)

    def test_plan(self):
        p=[dict(id='thermal',operation='heat_volume',parameters=dict(initial=[0]*13+[100]+[0]*13,shape=[3,3,3],steps=1,ratio=.1))]
        report=run_plan(p)
        self.assertTrue(verify_report(report))
        result=report['report']['results'][0]
        self.assertEqual(result['status'],'ok')
        self.assertAlmostEqual(result['result']['maximum'],40.)

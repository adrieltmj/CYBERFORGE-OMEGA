import math
import unittest
from omega_numerics import linear_system, damped_oscillator
from omega_workbench import run_plan, verify_report


class NumericalTests(unittest.TestCase):
    def test_pivot(self):
        r=linear_system([[0,2],[3,4]],[4,11])
        self.assertEqual(r['solution'],[1.,2.])
        self.assertEqual(r['residual_inf'],0.)

    def test_scaled(self):
        r=linear_system([[1e-9,2e-9],[3,4]],[5e-9,11])
        for x,y in zip(r['solution'],[1,2]): self.assertAlmostEqual(x,y)
        self.assertLess(r['backward_error'],1e-14)

    def test_singular(self):
        with self.assertRaises(ValueError): linear_system([[1,2],[2,4]],[1,2])

    def test_invalid(self):
        for a,b in (([],[]),([[1,2]],[1]),([[True]],[1]),([[1]],[float('nan')])):
            with self.assertRaises(ValueError): linear_system(a,b)

    def test_zero_rhs(self):
        self.assertEqual(linear_system([[2]],[0])['backward_error'],0.)

    def test_damped_reference(self):
        r=damped_oscillator(1,1,2,1,0,.01,100)
        self.assertAlmostEqual(r['position_m'],2/math.e,places=8)
        self.assertAlmostEqual(r['velocity_m_s'],-1/math.e,places=8)
        self.assertLess(r['final_energy_j'],r['initial_energy_j'])

    def test_undamped_reference(self):
        r=damped_oscillator(1,1,0,1,0,.01,100)
        self.assertAlmostEqual(r['position_m'],math.cos(1),places=8)

    def test_invalid_physics(self):
        for args in ((1,1,-1,1,0,.01,100),(1,1,2,1,0,1,1),(0,1,0,1,0,.01,1)):
            with self.assertRaises(ValueError): damped_oscillator(*args)

    def test_plan(self):
        p=[{'id':'solve','operation':'linear_system','parameters':{'matrix':[[2]],'rhs':[4]}}, {'id':'physics','operation':'damped_oscillator','parameters':{'mass':1,'stiffness':1,'damping':2,'position':1,'velocity':0,'dt':.01,'steps':100}}]
        r=run_plan(p)
        self.assertTrue(verify_report(r))
        self.assertEqual([x['status'] for x in r['report']['results']],['ok','ok'])

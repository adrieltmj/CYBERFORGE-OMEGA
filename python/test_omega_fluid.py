import unittest
from omega_fluid import advection_diffusion_1d, viscous_burgers_1d, _godunov
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report


class FluidTests(unittest.TestCase):
    def test_exact_periodic_shift(self):
        u = [1,2,3,4]
        for speed,expected in ((1,[4,1,2,3]),(-1,[2,3,4,1])):
            r = advection_diffusion_1d(u,speed,dt=1,steps=1)
            self.assertEqual(r['values'],expected)
            self.assertEqual(r['max_absolute_integral_drift'],0)
        self.assertEqual(u,[1,2,3,4])

    def test_diffusion_stencil(self):
        r = advection_diffusion_1d([0,0,1,0,0],0,diffusivity=.25,dt=1,steps=1)
        self.assertEqual(r['values'],[0,.25,.5,.25,0])
        self.assertEqual(r['final_integral'],1)
        self.assertLess(r['final_quadratic_integral'],r['initial_quadratic_integral'])

    def test_godunov_flux(self):
        for left,right,value in ((-1,1,0),(1,2,.5),(-2,-1,.5),
                                 (2,-1,2),(1,-2,2)):
            self.assertEqual(_godunov(left,right),value)

    def test_burgers_constant_and_conservation(self):
        r = viscous_burgers_1d([2]*5,dt=.1,steps=5)
        self.assertEqual(r['values'],[2]*5)
        self.assertEqual(r['max_absolute_integral_drift'],0)
        r = viscous_burgers_1d([-1,0,1,0],viscosity=.1,dt=.1,steps=100)
        self.assertLessEqual(r['max_absolute_integral_drift'],1e-12)
        self.assertLessEqual(r['max_initial_range_overshoot'],1e-12)
        self.assertLessEqual(r['max_step_quadratic_increase'],1e-12)
        self.assertLessEqual(r['max_step_variation_increase'],1e-12)
        self.assertFalse(r['navier_stokes_solver'])

    def test_reject_unstable_or_invalid(self):
        for kwargs in ({'dt':2},{'diffusivity':-1},{'spacing':0},
                       {'steps':2049},{'steps':100,'sample_every':1},
                       {'dt':True},{'diffusivity':.5,'dt':1}):
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                advection_diffusion_1d([0,1,0],1,**kwargs)
        with self.assertRaises(ValueError):
            viscous_burgers_1d([0,100,0],dt=1)
        with self.assertRaises(ValueError):
            viscous_burgers_1d([0,float('nan'),0])

    def test_sampling(self):
        r = advection_diffusion_1d([0,1,0],0,steps=11,sample_every=4)
        self.assertEqual(len(r['diagnostics']),4)
        self.assertAlmostEqual(r['diagnostics'][-1]['time_s'],1.1)
        self.assertEqual(r['cell_updates'],33)

    def test_catalogue_and_reports(self):
        names = {'advection_diffusion_1d','viscous_burgers_1d'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations']
                    if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples},names)
        for example in examples:
            r = run_plan([example],budget=CREDITS[example['operation']])
            self.assertTrue(verify_report(r))
            self.assertEqual(r['report']['results'][0]['status'],'ok')

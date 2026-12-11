import math
import unittest
from omega_multiphysics import thermomechanical_oscillator, coupled_thermal_transport
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report


class MultiphysicsTests(unittest.TestCase):
    def test_dissipation_and_balance(self):
        r = thermomechanical_oscillator(1,1,.5,1,0,300,10,dt=.005,steps=400)
        self.assertGreater(r['stored_heat_j'],0)
        self.assertGreater(r['temperature_k'],300)
        self.assertAlmostEqual(r['temperature_k'],300+r['stored_heat_j']/10)
        self.assertLess(r['max_absolute_energy_balance_residual_j'],1e-5)

    def test_no_damping(self):
        r = thermomechanical_oscillator(1,1,0,1,0,300,10,steps=100)
        self.assertEqual(r['stored_heat_j'],0)
        self.assertEqual(r['temperature_k'],300)

    def test_exact_uniform_exchange(self):
        r = coupled_thermal_transport([400]*3,[300]*3,0,0,0,2,3,1,dt=.1,steps=10)
        difference = 100*math.exp(-(1/2+1/3))
        self.assertAlmostEqual(r['fluid_temperature_k'][0],340+.6*difference)
        self.assertAlmostEqual(r['solid_temperature_k'][0],340-.4*difference)
        self.assertLess(r['max_relative_energy_drift'],1e-12)

    def test_uncoupled_periodic_transport(self):
        r = coupled_thermal_transport([300,400,300],[350]*3,1,0,0,2,3,0,dt=1,steps=1)
        self.assertEqual(r['fluid_temperature_k'],[300,300,400])
        self.assertEqual(r['solid_temperature_k'],[350]*3)
        self.assertEqual(r['max_absolute_energy_drift_j'],0)

    def test_nonuniform_energy_and_bounds(self):
        r = coupled_thermal_transport([300,400,500],[350,350,350],-.4,.1,.2,2,3,1,steps=100)
        self.assertLess(r['max_relative_energy_drift'],1e-12)
        self.assertLess(r['max_temperature_overshoot_k'],1e-10)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            thermomechanical_oscillator(1,1,-1,1,0,300,10)
        with self.assertRaises(ValueError):
            thermomechanical_oscillator(1,100,1,1,0,300,10,dt=1)
        with self.assertRaises(ValueError):
            coupled_thermal_transport([300]*3,[300]*3,2,1,0,2,3,1,dt=1)
        with self.assertRaises(ValueError):
            coupled_thermal_transport([300]*3,[300]*2,0,0,0,2,3,1)

    def test_catalogue_and_report(self):
        names = {'thermomechanical_oscillator','coupled_thermal_transport'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations']
                    if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples},names)
        for example in examples:
            r = run_plan([example],budget=CREDITS[example['operation']])
            self.assertTrue(verify_report(r))
            self.assertEqual(r['report']['results'][0]['status'],'ok')

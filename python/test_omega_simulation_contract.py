import unittest
from omega_simulation_contract import simulation_grid_plan, simulation_capabilities, SOLVER_CONTRACTS
from omega_operations import OPERATIONS, CREDITS
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report
from omega_cosmos import heat_grid, wave_line
from omega_science_plus import heat_diffusion


class SimulationContractTests(unittest.TestCase):
    def test_analytic_diffusion_plan(self):
        r = simulation_grid_plan('heat_diffusion',1,.5,1,1,[5],safety_factor=1)
        self.assertEqual(r['step_count'],2)
        self.assertEqual(r['dt_s'],.5)
        self.assertEqual(r['solver_parameters'],{'ratio':.5,'steps':2})
        self.assertEqual(r['interior_update_budget'],6)
        out = heat_diffusion([0,0,100,0,0],**r['solver_parameters'])
        self.assertLessEqual(out['maximum'],100)
        self.assertFalse(r['simulation_performed'])

    def test_two_dimensional_plan(self):
        r = simulation_grid_plan('heat_grid',1,1,1,1,[3,3],safety_factor=1)
        self.assertEqual(r['step_count'],4)
        self.assertEqual(r['solver_parameters'],{'ratio':.25,'steps':4})
        out = heat_grid([[0,0,0],[0,100,0],[0,0,0]],**r['solver_parameters'])
        self.assertEqual(out['temperature_grid'],[[0,0,0],[0,0,0],[0,0,0]])

    def test_wave_plan(self):
        r = simulation_grid_plan('wave_line',1,1,1,2,[5],safety_factor=1)
        self.assertEqual(r['step_count'],2)
        self.assertEqual(r['solver_parameters'],{'courant':1.,'steps':2})
        self.assertEqual(r['coefficient_unit'],'m/s')
        out = wave_line([0,0,1,0,0],**r['solver_parameters'])
        self.assertLessEqual(out['absolute_energy_drift'],1e-12)

    def test_invalid_and_budget(self):
        args = ('heat_grid',1,1,1,1,[3,3])
        for index,value in ((0,'unknown'),(1,float('nan')),(2,0),(3,True),
                            (4,-1),(5,[3,17]),(5,[3])):
            bad = list(args)
            bad[index] = value
            with self.subTest(index=index,value=value), self.assertRaises(ValueError):
                simulation_grid_plan(*bad)
        with self.assertRaises(ValueError):
            simulation_grid_plan(*args,safety_factor=True)
        with self.assertRaises(ValueError):
            simulation_grid_plan('heat_grid',100,1,1,1,[3,3])

    def test_inventory(self):
        r = simulation_capabilities()
        expected = {name for name,(module,_) in OPERATIONS.items() if module=='COSMOS'}
        self.assertEqual({o['name'] for o in r['operations']},expected)
        self.assertTrue(set(SOLVER_CONTRACTS)<=expected)
        self.assertFalse(r['runtime_verified'])

    def test_catalogue(self):
        names = {'simulation_grid_plan','simulation_capabilities'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations']
                    if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples},names)
        for example in examples:
            r = run_plan([example],budget=CREDITS[example['operation']])
            self.assertTrue(verify_report(r))
            self.assertEqual(r['report']['results'][0]['status'],'ok')

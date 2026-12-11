import math
import unittest
from omega_thermodynamics import R, ideal_gas_process, carnot_cycle
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report


class ThermodynamicsTests(unittest.TestCase):
    def test_isothermal(self):
        r = ideal_gas_process(1,300,.01,'isothermal',.02)
        self.assertAlmostEqual(r['work_by_gas_j'],R*300*math.log(2))
        self.assertEqual(r['heat_into_gas_j'],r['work_by_gas_j'])
        self.assertEqual(r['delta_internal_energy_j'],0)
        self.assertAlmostEqual(r['delta_entropy_j_k'],R*math.log(2))
        self.assertAlmostEqual(r['initial']['pressure_pa']/r['final']['pressure_pa'],2)

    def test_isochoric_isobaric(self):
        a = ideal_gas_process(1,300,.01,'isochoric',600)
        self.assertEqual(a['work_by_gas_j'],0)
        self.assertAlmostEqual(a['heat_into_gas_j'],450*R)
        b = ideal_gas_process(1,300,.01,'isobaric',.02)
        self.assertAlmostEqual(b['final']['temperature_k'],600)
        self.assertAlmostEqual(b['work_by_gas_j'],300*R)
        self.assertAlmostEqual(b['heat_into_gas_j'],750*R)
        self.assertAlmostEqual(b['first_law_residual_j'],0,places=9)

    def test_adiabatic_roundtrip(self):
        r = ideal_gas_process(1,400,.01,'adiabatic',.02)
        self.assertEqual(r['heat_into_gas_j'],0)
        self.assertAlmostEqual(r['delta_entropy_j_k'],0,places=11)
        self.assertAlmostEqual(r['final']['temperature_k'],400*2**(-2/3))
        back = ideal_gas_process(1,r['final']['temperature_k'],.02,'adiabatic',.01)
        self.assertAlmostEqual(back['final']['temperature_k'],400)
        self.assertAlmostEqual(r['work_by_gas_j']+back['work_by_gas_j'],0,places=9)

    def test_carnot(self):
        r = carnot_cycle(1,600,300,.01)
        self.assertAlmostEqual(r['efficiency'],.5,places=12)
        self.assertAlmostEqual(r['net_work_j'],300*R*math.log(2))
        for name in ('net_internal_energy_change_j','net_gas_entropy_change_j_k',
                     'reservoir_entropy_change_j_k','first_law_residual_j',
                     'relative_temperature_closure_error','efficiency_absolute_error'):
            self.assertAlmostEqual(r[name],0,places=9)
        self.assertEqual(len(r['states']),5)

    def test_invalid(self):
        for args in ((True,300,.01,'isothermal',.02),(1,0,.01,'isothermal',.02),
                     (1,300,.01,'invalid',.02),(1,300,.01,'adiabatic',0),
                     (1,300,.01,'isobaric',1000)):
            with self.assertRaises(ValueError):
                ideal_gas_process(*args)
        with self.assertRaises(ValueError):
            carnot_cycle(1,300,300,.01)
        with self.assertRaises(ValueError):
            carnot_cycle(1,600,300,.01,expansion_ratio=1)

    def test_catalogue(self):
        names = {'ideal_gas_process','carnot_cycle'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations']
                    if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples},names)
        for example in examples:
            report = run_plan([example],budget=CREDITS[example['operation']])
            self.assertTrue(verify_report(report))
            self.assertEqual(report['report']['results'][0]['status'],'ok')

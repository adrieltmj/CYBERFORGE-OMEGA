import math
import unittest
from omega_electromagnetism import COULOMB_K, electrostatic_field, charged_particle_uniform
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report


class ElectromagnetismTests(unittest.TestCase):
    def test_coulomb_reference(self):
        r = electrostatic_field([1e-6],[[0,0,0]],[[2,0,0]])
        self.assertAlmostEqual(r['potential_v'][0],COULOMB_K*1e-6/2)
        self.assertAlmostEqual(r['electric_field_v_m'][0][0],COULOMB_K*1e-6/4)
        self.assertEqual(r['electric_field_v_m'][0][1:],[0,0])

    def test_superposition_and_exclusion(self):
        r = electrostatic_field([1e-6,1e-6],[[-1,0,0],[1,0,0]],[[0,0,0]])
        self.assertEqual(r['electric_field_v_m'],[[0,0,0]])
        self.assertAlmostEqual(r['potential_v'][0],2*COULOMB_K*1e-6)
        with self.assertRaises(ValueError):
            electrostatic_field([1],[[0,0,0]],[[0,0,0]])

    def test_electric_acceleration(self):
        r = charged_particle_uniform(1,2,[0,0,0],[0,0,0],[2,0,0],[0,0,0],
                                      dt=.1,steps=10)
        self.assertAlmostEqual(r['position_m'][0],.5)
        self.assertAlmostEqual(r['velocity_m_s'][0],1)
        self.assertAlmostEqual(r['electric_work_j'],1)
        self.assertAlmostEqual(r['max_absolute_work_energy_residual_j'],0,places=12)

    def test_magnetic_rotation(self):
        r = charged_particle_uniform(1,1,[0,0,0],[1,0,0],[0,0,0],[0,0,1],
                                      dt=.01,steps=100)
        self.assertAlmostEqual(r['velocity_m_s'][0],math.cos(1),places=4)
        self.assertAlmostEqual(r['velocity_m_s'][1],-math.sin(1),places=4)
        self.assertAlmostEqual(r['final_kinetic_energy_j'],.5,places=12)
        self.assertLess(r['max_absolute_work_energy_residual_j'],1e-12)

    def test_invalid(self):
        args = (1,1,[0,0,0],[1,0,0],[0,0,0],[0,0,1])
        for kw in ({'dt':1},{'steps':4097},{'dt':True},{'steps':100,'sample_every':1}):
            with self.assertRaises(ValueError):
                charged_particle_uniform(*args,**kw)
        with self.assertRaises(ValueError):
            charged_particle_uniform(1,1,[0,0,0],[0,0,0],[1e6,0,0],[0,0,0],dt=1,steps=100)
        with self.assertRaises(ValueError):
            electrostatic_field([float('nan')],[[0,0,0]],[[1,0,0]])

    def test_catalogue_and_report(self):
        names = {'electrostatic_field','charged_particle_uniform'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations']
                    if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples},names)
        for example in examples:
            report = run_plan([example],budget=CREDITS[example['operation']])
            self.assertTrue(verify_report(report))
            self.assertEqual(report['report']['results'][0]['status'],'ok')

import math
import unittest
from omega_cosmos import heat_grid, wave_line
from omega_workbench import run_plan, verify_report


class CosmosTests(unittest.TestCase):
    def test_heat_reference(self):
        r=heat_grid([[0,0,0],[0,100,0],[0,0,0]],.2,1)
        self.assertAlmostEqual(r['temperature_grid'][1][1],20)
        self.assertEqual(r['temperature_grid'][0],[0,0,0])

    def test_heat_bounds(self):
        g=[[0,1,2,3],[4,100,50,7],[8,9,10,11]]
        r=heat_grid(g,.25,256); u=r['temperature_grid']
        self.assertEqual(u[0],g[0]); self.assertEqual(u[-1],g[-1])
        self.assertEqual([row[0] for row in u],[row[0] for row in g])
        self.assertEqual([row[-1] for row in u],[row[-1] for row in g])
        self.assertGreaterEqual(r['minimum'],0); self.assertLessEqual(r['maximum'],100)
        self.assertEqual(heat_grid([[7]*4 for _ in range(4)],.25,256)['temperature_grid'],[[7]*4 for _ in range(4)])

    def test_wave_mode(self):
        initial=[0.]+[math.sin(math.pi*i/8) for i in range(1,8)]+[0.]
        r=wave_line(initial,1,20)
        for x,y in zip(r['displacement'],initial): self.assertAlmostEqual(x,y*math.cos(20*math.pi/8),places=12)
        self.assertLess(r['absolute_energy_drift'],1e-12)

    def test_wave_energy(self):
        r=wave_line([0,0,1,0,0],.75,512)
        self.assertLess(r['absolute_energy_drift'],1e-12)
        self.assertEqual(r['displacement'][0],0); self.assertEqual(r['displacement'][-1],0)
        self.assertEqual(wave_line([0,0,0])['absolute_energy_drift'],0)

    def test_invalid(self):
        for g,r,s in [([[0]*3]*3,.26,1),([[0]*3]*3,True,1),([[0]*3]*3,.2,257),([[0]*3,[1]*4,[0]*3],.2,1)]:
            with self.assertRaises(ValueError): heat_grid(g,r,s)
        for a,c,s in [([1,0,0],.5,1),([0,1,0],1.1,1),([0,1,0],True,1),([0,1,0],.5,513)]:
            with self.assertRaises(ValueError): wave_line(a,c,s)

    def test_plan(self):
        plan=[dict(id='heat',operation='heat_grid',parameters={'initial':[[0,0,0],[0,100,0],[0,0,0]]}),dict(id='wave',operation='wave_line',parameters={'initial':[0,1,0]})]
        r=run_plan(plan); self.assertTrue(verify_report(r)); self.assertEqual([x['status'] for x in r['report']['results']],['ok','ok'])

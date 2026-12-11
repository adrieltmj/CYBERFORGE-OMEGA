"""Independent edge-case and buffer reuse regression checks."""
import math
import random
import unittest
from omega_cosmos import heat_grid, wave_line


def heat_reference(initial, ratio, steps):
    u = [list(map(float,row)) for row in initial]
    for _ in range(steps):
        v = [row[:] for row in u]
        for i in range(1,len(u)-1):
            for j in range(1,len(u[0])-1):
                v[i][j]=(1-4*ratio)*u[i][j]+ratio*(u[i-1][j]+u[i+1][j]+u[i][j-1]+u[i][j+1])
        u=v
    return u


def wave_reference(initial, courant, steps):
    a=list(map(float,initial)); r=courant**2
    b=[0.]+[a[i]+.5*r*(a[i-1]-2*a[i]+a[i+1]) for i in range(1,len(a)-1)]+[0.]
    for _ in range(1,steps):
        c=[0.]+[2*b[i]-a[i]+r*(b[i-1]-2*b[i]+b[i+1]) for i in range(1,len(b)-1)]+[0.]
        a,b=b,c
    return b


class CosmosStabilityTests(unittest.TestCase):
    def test_heat_buffer_equivalence(self):
        rng=random.Random(996)
        for h,w in ((3,3),(3,16),(16,3),(16,16),(7,11)):
            initial=[[rng.uniform(-100,100) for _ in range(w)] for _ in range(h)]
            snapshot=[row[:] for row in initial]
            for ratio in (.01,.2,.25):
                for steps in (1,2,3,17,256):
                    result=heat_grid(initial,ratio,steps)['temperature_grid']
                    self.assertEqual(result,heat_reference(initial,ratio,steps))
                    self.assertEqual(result[0],initial[0]); self.assertEqual(result[-1],initial[-1])
                    self.assertTrue(all(r[0]==s[0] and r[-1]==s[-1] for r,s in zip(result,initial)))
                    self.assertGreaterEqual(min(map(min,result)),min(map(min,initial))-1e-10)
                    self.assertLessEqual(max(map(max,result)),max(map(max,initial))+1e-10)
            self.assertEqual(initial,snapshot)

    def test_wave_buffer_equivalence(self):
        rng=random.Random(997)
        for n in (3,8,33,128):
            initial=[0.]+[rng.uniform(-10,10) for _ in range(n-2)]+[0.]
            snapshot=initial[:]
            for courant in (.1,.5,1.):
                for steps in (1,2,3,17,512):
                    r=wave_line(initial,courant,steps)
                    self.assertEqual(r['displacement'],wave_reference(initial,courant,steps))
                    self.assertLessEqual(r['absolute_energy_drift'],1e-8*max(1.,r['initial_discrete_energy']))
                    self.assertEqual(r['displacement'][0],0.)
                    self.assertEqual(r['displacement'][-1],0.)
            self.assertEqual(initial,snapshot)

    def test_wave_cfl_limit_modal_solution(self):
        n=64; mode=17; steps=512
        initial=[0.]+[math.sin(mode*math.pi*i/n) for i in range(1,n)]+[0.]
        actual=wave_line(initial,1.,steps)['displacement']
        for a,x in zip(actual,initial):
            self.assertAlmostEqual(a,math.cos(steps*mode*math.pi/n)*x,places=9)

    def test_equilibrium_at_stability_limits(self):
        self.assertEqual(heat_grid([[7.]*16 for _ in range(16)],.25,256)['temperature_grid'],[[7.]*16 for _ in range(16)])
        self.assertEqual(wave_line([0.]*128,1.,512)['displacement'],[0.]*128)

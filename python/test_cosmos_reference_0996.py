"""COSMOS reference checks for the OMEGA 0.99.6 validation workstream.

Analytic continuous solutions and exact discrete modes are independent
reference oracles. These tests cover the five COSMOS operations in the
visible 0.66 baseline; passing them is not an industrial certification.
Run: python -m unittest discover -s python -p test_cosmos_reference_0996.py -v
"""
import math
import unittest

from omega_primitives import oscillator
from omega_numerics import damped_oscillator
from omega_science_plus import heat_diffusion
from omega_cosmos import heat_grid, wave_line


class CosmosPhysicsReference(unittest.TestCase):
    def assert_close(self, actual, expected, atol=1e-10, rtol=1e-9):
        self.assertTrue(math.isfinite(actual))
        self.assertLessEqual(abs(actual - expected), atol + rtol * abs(expected))

    def test_harmonic_analytic_solution(self):
        r = oscillator(2., 8., 1.2, -.3, .01, 300)
        t, w = 3., 2.
        self.assert_close(r['time_s'], t)
        self.assert_close(r['position_m'], 1.2*math.cos(w*t)-.3/w*math.sin(w*t), atol=1e-7)
        self.assert_close(r['velocity_m_s'], -1.2*w*math.sin(w*t)-.3*math.cos(w*t), atol=2e-7)
        self.assertLess(r['relative_energy_drift'], 1e-7)

    def test_harmonic_rk4_refinement(self):
        errors = []
        for dt, steps in ((.1, 10), (.05, 20), (.025, 40)):
            r = oscillator(1., 1., 1., 0., dt, steps)
            errors.append(math.hypot(r['position_m']-math.cos(1.), r['velocity_m_s']+math.sin(1.)))
        for coarse, fine in zip(errors, errors[1:]):
            self.assertGreater(coarse, 12*fine)
            self.assertLess(coarse, 20*fine)

    def test_harmonic_zero_equilibrium(self):
        r = oscillator(1., 4., 0., 0., .01, 300)
        for name in ('position_m', 'velocity_m_s', 'initial_energy_j',
                     'final_energy_j', 'relative_energy_drift'):
            self.assertEqual(r[name], 0.)

    def test_damped_analytic_solution(self):
        r = damped_oscillator(1., 4., .4, 1., 0., .01, 300)
        t, gamma = 3., .2
        wd = math.sqrt(4-gamma**2)
        x = math.exp(-gamma*t)*(math.cos(wd*t)+gamma/wd*math.sin(wd*t))
        v = -4/wd*math.exp(-gamma*t)*math.sin(wd*t)
        self.assert_close(r['position_m'], x, atol=1e-7)
        self.assert_close(r['velocity_m_s'], v, atol=2e-7)

    def test_damped_energy_and_sampling(self):
        r = damped_oscillator(1., 4., .4, 1., 0., .01, 302, sample_every=7)
        trace = r['trajectory']
        self.assertEqual(len(trace), 45)
        self.assert_close(trace[0][0], 0.)
        self.assert_close(trace[-1][0], 3.02)
        energies = [.5*(4*x*x+v*v) for _, x, v in trace]
        self.assertTrue(all(b <= a+1e-10 for a, b in zip(energies, energies[1:])))
        self.assert_close(energies[0], r['initial_energy_j'])
        self.assert_close(energies[-1], r['final_energy_j'])
        self.assertLess(energies[-1], energies[0])

    def test_heat_1d_discrete_mode(self):
        n, ratio, steps = 16, .25, 32
        u = [math.sin(math.pi*i/n) for i in range(n+1)]
        u[0] = u[-1] = 0.
        amp = (1-4*ratio*math.sin(math.pi/(2*n))**2)**steps
        r = heat_diffusion(u, ratio, steps)
        for actual, initial in zip(r['temperature'], u):
            self.assert_close(actual, amp*initial)
        self.assertGreaterEqual(r['minimum'], 0.)
        self.assertLessEqual(r['maximum'], 1.)

    def test_heat_1d_continuum_refinement(self):
        errors = []
        for n, steps in ((16, 32), (32, 128)):
            ratio = .25
            u = [math.sin(math.pi*i/n) for i in range(n+1)]
            u[0] = u[-1] = 0.
            expected = math.exp(-math.pi**2*ratio*steps/n**2)
            actual = heat_diffusion(u, ratio, steps)['temperature'][n//2]
            errors.append(abs(actual-expected))
        self.assertGreater(errors[0], 3*errors[1])
        self.assertLess(errors[0], 5*errors[1])

    def test_heat_1d_stationary_gradient(self):
        u = [float(i-4) for i in range(9)]
        for a, b in zip(heat_diffusion(u, .5, 100)['temperature'], u):
            self.assert_close(a, b)

    def test_heat_2d_discrete_mode(self):
        n, ratio, steps = 8, .2, 40
        u = [[math.sin(math.pi*i/n)*math.sin(math.pi*j/n)
              if 0<i<n and 0<j<n else 0. for j in range(n+1)] for i in range(n+1)]
        amp = (1-8*ratio*math.sin(math.pi/(2*n))**2)**steps
        r = heat_grid(u, ratio, steps)
        for i, row in enumerate(r['temperature_grid']):
            for j, value in enumerate(row):
                self.assert_close(value, amp*u[i][j])
                self.assert_close(value, r['temperature_grid'][j][i])
        self.assertGreaterEqual(r['minimum'], 0.)
        self.assertLessEqual(r['maximum'], 1.)

    def test_heat_2d_affine_equilibrium(self):
        u = [[float(2*i-3*j+1) for j in range(7)] for i in range(5)]
        r = heat_grid(u, .25, 100)
        for row, expected in zip(r['temperature_grid'], u):
            for a, b in zip(row, expected):
                self.assert_close(a, b)

    def test_wave_discrete_mode_and_energy(self):
        n, courant, steps = 32, .75, 300
        u = [math.sin(math.pi*i/n) for i in range(n+1)]
        u[0] = u[-1] = 0.
        theta = 2*math.asin(courant*math.sin(math.pi/(2*n)))
        r = wave_line(u, courant, steps)
        for actual, initial in zip(r['displacement'], u):
            self.assert_close(actual, math.cos(steps*theta)*initial)
        self.assertEqual(r['displacement'][0], 0.)
        self.assertEqual(r['displacement'][-1], 0.)
        self.assertGreater(r['initial_discrete_energy'], 0.)
        self.assert_close(r['final_discrete_energy'], r['initial_discrete_energy'])

    def test_unstable_or_invalid_inputs_rejected(self):
        cases = (
            (oscillator, (1., 4., 1., 0., .2, 10)),
            (oscillator, (0., 4., 1., 0., .01, 10)),
            (damped_oscillator, (1., 4., -.1, 1., 0., .01, 10)),
            (heat_diffusion, ([0., 1., 0.], .5001, 10)),
            (heat_grid, ([[0.,0.,0.],[0.,1.,0.],[0.,0.,0.]], .2501, 10)),
            (heat_grid, ([[0.,0.,0.],[0.,1.,0.],[0.,0.,0.,0.]], .2, 10)),
            (wave_line, ([0.,1.,0.], 1.001, 10)),
            (wave_line, ([1.,1.,0.], .5, 10)),
            (wave_line, ([0.,float('nan'),0.], .5, 10)),
            (heat_diffusion, ([0.,1.,0.], .25, True)),
        )
        for fn, args in cases:
            with self.subTest(operation=fn.__name__, args=args):
                with self.assertRaises(ValueError):
                    fn(*args)


if __name__ == '__main__':
    unittest.main()

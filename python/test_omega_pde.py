import copy
import unittest
from omega_pde import poisson_grid
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report


def zeros(rows, cols):
    return [[0]*cols for _ in range(rows)]


class PoissonTests(unittest.TestCase):
    def test_single_interior_and_spacing(self):
        source = zeros(3,3)
        source[1][1] = 16
        result = poisson_grid(zeros(3,3), source, spacing=0.5)
        self.assertEqual(result['values'][1][1], 1)
        self.assertEqual(result['sweeps'],1)
        self.assertEqual(result['residual_inf'],0)
        self.assertTrue(result['converged'])

    def test_manufactured_rectangular_solution(self):
        rows,cols = 7,9
        a = [i*(rows-1-i) for i in range(rows)]
        b = [j*(cols-1-j) for j in range(cols)]
        exact = [[x*y for y in b] for x in a]
        source = zeros(rows,cols)
        for i in range(1,rows-1):
            for j in range(1,cols-1):
                source[i][j] = 2*(a[i]+b[j])
        boundary = zeros(rows,cols)
        before = copy.deepcopy((boundary,source))
        result = poisson_grid(boundary,source,tolerance=1e-9,max_sweeps=2048)
        self.assertTrue(result['converged'])
        self.assertLessEqual(result['residual_inf'],1e-9)
        self.assertFalse(result['continuous_error_certified'])
        for actual,expected in zip(result['values'],exact):
            for value,target in zip(actual,expected):
                self.assertAlmostEqual(value,target,places=7)
        self.assertEqual((boundary,source),before)

    def test_harmonic_affine_boundary(self):
        rows,cols = 5,6
        exact = [[2*i-3*j+5 for j in range(cols)] for i in range(rows)]
        boundary = [[exact[i][j] if i in (0,rows-1) or j in (0,cols-1)
                     else 0 for j in range(cols)] for i in range(rows)]
        result = poisson_grid(boundary,zeros(rows,cols))
        self.assertTrue(result['converged'])
        for actual,expected in zip(result['values'],exact):
            for value,target in zip(actual,expected):
                self.assertAlmostEqual(value,target,places=6)

    def test_zero_solution_and_partial_result(self):
        result = poisson_grid(zeros(16,16),zeros(16,16))
        self.assertTrue(result['converged'])
        self.assertEqual(result['sweeps'],0)
        self.assertEqual(result['interior_updates'],0)
        source = [[0]*5]+[[0,1,1,1,0] for _ in range(3)]+[[0]*5]
        result = poisson_grid(zeros(5,5),source,max_sweeps=1)
        self.assertFalse(result['converged'])
        self.assertEqual(result['reason'],'sweep_limit')
        self.assertEqual(result['interior_updates'],9)
        self.assertGreater(result['residual_inf'],result['tolerance'])
        self.assertEqual(result['values'][0],[0]*5)

    def test_invalid_parameters(self):
        g = zeros(3,3)
        for kwargs in ({'boundary':zeros(2,3)},{'source':zeros(3,4)},
                       {'source':[[1,0,0],[0,0,0],[0,0,0]]},
                       {'boundary':[[0,0,0],[0,1,0],[0,0,0]]},
                       {'source':[[0,0,0],[0,True,0],[0,0,0]]},
                       {'boundary':zeros(17,3)},{'spacing':0},
                       {'tolerance':float('nan')},{'max_sweeps':True},
                       {'max_sweeps':2049}):
            params = dict(boundary=g,source=g)
            params.update(kwargs)
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                poisson_grid(**params)

    def test_catalogue_report(self):
        example = next(o['example'] for m in catalog()['modules'] for o in m['operations']
                       if o['name']=='poisson_grid')
        report = run_plan([example])
        self.assertTrue(verify_report(report))
        record = report['report']['results'][0]
        self.assertEqual(record['module'],'NEWTON')
        self.assertEqual(record['status'],'ok')
        self.assertTrue(record['result']['converged'])

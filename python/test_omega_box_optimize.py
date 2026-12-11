import copy
import unittest
from omega_box_optimize import box_quadratic_minimize
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report


class BoxQuadraticTests(unittest.TestCase):
    def test_interior_reference(self):
        result = box_quadratic_minimize([[4,1],[1,3]], [1,2], [-2,-2], [2,2])
        self.assertTrue(result['converged'])
        self.assertAlmostEqual(result['solution'][0],1/11)
        self.assertAlmostEqual(result['solution'][1],7/11)
        self.assertAlmostEqual(result['objective'],-15/22)
        self.assertEqual(result['active_lower'],[])
        self.assertEqual(result['active_upper'],[])
        self.assertFalse(result['objective_gap_certified'])

    def test_active_bounds_and_fixed_coordinate(self):
        a = [[2,0,0],[0,2,0],[0,0,2]]
        result = box_quadratic_minimize(a,[-4,6,20],[0,-1,1],[2,2,1])
        self.assertEqual(result['solution'],[0,2,1])
        self.assertEqual(result['gradient'],[4,-2,-18])
        self.assertEqual(result['objective'],-27)
        self.assertEqual(result['active_lower'],[0])
        self.assertEqual(result['active_upper'],[1])
        self.assertEqual(result['fixed_coordinates'],[2])
        self.assertEqual(result['kkt_residual_inf'],0)
        self.assertTrue(result['converged'])

    def test_coupled_boundary_reference_and_input_ownership(self):
        args = ([[4,1],[1,3]],[3,2],[0,0],[0.5,2])
        original = copy.deepcopy(args)
        result = box_quadratic_minimize(*args)
        self.assertTrue(result['converged'])
        self.assertEqual(result['solution'],[0.5,0.5])
        self.assertEqual(result['gradient'],[-0.5,0])
        self.assertEqual(result['active_upper'],[0])
        self.assertEqual(args,original)

    def test_partial_and_initial_optimum(self):
        result = box_quadratic_minimize([[2,1],[1,2]],[1,1],[-1,-1],[1,1],max_sweeps=1)
        self.assertFalse(result['converged'])
        self.assertEqual(result['reason'],'sweep_limit')
        self.assertEqual(result['sweeps'],1)
        self.assertGreater(result['kkt_residual_inf'],result['tolerance'])
        self.assertEqual(box_quadratic_minimize([[2]],[0],[-1],[1])['sweeps'],0)

    def test_invalid_inputs(self):
        for kwargs in ({'matrix':[[1,2],[2,1]]},{'matrix':[[2,1],[0,2]]},
                       {'matrix':[[1,1],[1,1]]},{'matrix':[[0,0],[0,2]]},
                       {'rhs':[True,1]},{'rhs':[float('nan'),1]},
                       {'lower':[2,0]},{'upper':[1]},{'tolerance':0},
                       {'max_sweeps':True},{'max_sweeps':513}):
            params = dict(matrix=[[2,0],[0,2]],rhs=[1,1],lower=[0,0],upper=[1,1])
            params.update(kwargs)
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                box_quadratic_minimize(**params)

    def test_catalogue_and_report(self):
        example = next(o['example'] for m in catalog()['modules'] for o in m['operations']
                       if o['name']=='box_quadratic_minimize')
        envelope = run_plan([example])
        self.assertTrue(verify_report(envelope))
        result = envelope['report']['results'][0]
        self.assertEqual(result['module'],'NEWTON')
        self.assertEqual(result['status'],'ok')
        self.assertTrue(result['result']['converged'])

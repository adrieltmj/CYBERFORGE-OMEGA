import itertools
import random
import unittest
from unittest.mock import patch
from omega_optimization import box_least_squares,resource_allocate
from omega_creation import design_goal
from omega_workbench import run_plan,verify_report


class OptimizationTests(unittest.TestCase):
    def test_box_active_bound(self):
        r=box_least_squares([[1,0],[0,1]],[4,2],[0,0],[3,3],ridge=0)
        self.assertTrue(r['converged'])
        self.assertAlmostEqual(r['solution'][0],3,places=10)
        self.assertAlmostEqual(r['solution'][1],2,places=7)
        self.assertAlmostEqual(r['objective'],.5,places=10)
        self.assertLessEqual(r['estimated_lower_bound'],r['objective'])
        self.assertTrue(all(a>=b for a,b in zip(r['objective_history'],r['objective_history'][1:])))

    def test_ridge_and_zero_matrix(self):
        r=box_least_squares([[2]],[6],[-10],[10],ridge=2)
        self.assertTrue(r['converged'])
        self.assertAlmostEqual(r['solution'][0],2.,places=12)
        r=box_least_squares([[0]],[3],[1],[2],ridge=0)
        self.assertTrue(r['converged'])
        self.assertEqual(r['solution'],[1.])
        self.assertEqual(r['objective'],4.5)

    def test_iteration_limit(self):
        r=box_least_squares([[1,0],[0,1]],[2,2],[0,0],[4,4],ridge=0,iterations=1)
        self.assertFalse(r['converged'])
        self.assertEqual(r['iterations'],1)

    def test_integer_exhaustive(self):
        rng=random.Random(42)
        for _ in range(24):
            w=[rng.randint(1,9) for _ in range(8)]
            v=[rng.randint(0,20) for _ in range(8)]
            cap=rng.randint(0,25)
            r=resource_allocate(w,v,cap)
            expected=max((sum(b*x for b,x in zip(bits,v)),-sum(b*x for b,x in zip(bits,w))) for bits in itertools.product((0,1),repeat=len(w)) if sum(b*x for b,x in zip(bits,w))<=cap)
            self.assertEqual((r['total_value'],-r['total_weight']),expected)
            self.assertEqual(r,resource_allocate(w,v,cap))
            self.assertTrue(r['optimal'])
            self.assertEqual(len(set(r['selected_indices'])),len(r['selected_indices']))

    def test_rejections(self):
        with self.assertRaises(ValueError): box_least_squares([[1]],[1],[2],[1])
        with self.assertRaises(ValueError): box_least_squares([[1]],[1],[0],[1],ridge=-1)
        with self.assertRaises(ValueError): box_least_squares([[1]*32 for _ in range(128)],[1]*128,[0]*32,[1]*32,iterations=1024)
        with self.assertRaises(ValueError): resource_allocate([True],[1],1)
        with self.assertRaises(ValueError): resource_allocate([1],[1],4097)

    def test_creation_and_reports(self):
        cases=[('constrained_fit',dict(matrix=[[1]],rhs=[2],lower=[0],upper=[1],ridge=0),'box_least_squares'),
               ('resource_design',dict(weights=[2,3],values=[4,7],capacity=3),'resource_allocate')]
        for goal,p,op in cases:
            with patch('omega_workbench._run_validated_plan') as solver:
                d=design_goal(goal,p)
                solver.assert_not_called()
            self.assertFalse(d['executed'])
            self.assertEqual(d['plan'][0]['operation'],op)
            report=run_plan(d['plan'])
            self.assertTrue(verify_report(report))
            self.assertEqual(report['report']['results'][0]['status'],'ok')

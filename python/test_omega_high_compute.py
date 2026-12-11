import math
import os
import unittest
from unittest.mock import patch
from omega_high_compute import matrix_product_parallel,least_squares_qr,tridiagonal_solve
from omega_bridge import native_path
from omega_workbench import run_plan,verify_report


class HighComputeTests(unittest.TestCase):
    def test_matrix_extended_budget(self):
        a=[[1.]*32 for _ in range(32)]
        b=[[1. if i==j else 0. for j in range(32)] for i in range(32)]
        result=matrix_product_parallel(a,b,backend='python')
        self.assertEqual(result['values'],a)
        self.assertEqual(result['backend'],'python')
        with self.assertRaises(ValueError): matrix_product_parallel(a,b,workers=9)
        with self.assertRaises(ValueError): matrix_product_parallel([[0.]*33 for _ in range(33)],[[0.]*33 for _ in range(33)])

    def test_qr(self):
        result=least_squares_qr([[1,0],[1,1],[1,2]],[1,3,5])
        for x,y in zip(result['solution'],[1,2]): self.assertAlmostEqual(x,y,places=12)
        self.assertLess(result['normal_residual_l2'],1e-10)
        self.assertEqual(result['rank'],2)
        with self.assertRaises(ValueError): least_squares_qr([[1,2],[2,4]],[1,2])

    def test_tridiagonal_1024(self):
        n=1024
        result=tridiagonal_solve([-1]*(n-1),[4]*n,[-1]*(n-1),[3]+[2]*(n-2)+[3])
        self.assertLess(max(abs(v-1) for v in result['solution']),1e-12)
        self.assertLess(result['backward_error'],1e-12)
        with self.assertRaises(ValueError): tridiagonal_solve([1],[1,1],[1],[1,1])

    def test_plan(self):
        plan=[dict(id='qr',operation='least_squares_qr',parameters=dict(matrix=[[1,0],[1,1],[1,2]],rhs=[1,3,5]))]
        report=run_plan(plan)
        self.assertTrue(verify_report(report))
        self.assertEqual(report['report']['results'][0]['status'],'ok')

    @unittest.skipUnless(native_path().is_file() and os.access(native_path(),os.X_OK),'native executable not built')
    def test_native_parallel_matrix(self):
        a=[[float((i+j)%7) for j in range(32)] for i in range(32)]
        b=[[float((i-j)%5) for j in range(32)] for i in range(32)]
        expected=matrix_product_parallel(a,b,backend='python')['values']
        for workers in [1,4,8]:
            actual=matrix_product_parallel(a,b,workers=workers,backend='rust')
            self.assertEqual(actual['backend'],'rust')
            self.assertEqual(actual['values'],expected)
            projected=matrix_product_parallel(a,b,workers=workers,backend='rust',verification='projected')
            self.assertEqual(projected['values'],expected)
            self.assertEqual(projected['verification'],'deterministic_projection_screen')

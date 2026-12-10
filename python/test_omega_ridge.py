import copy
import math
import random
import unittest
from omega_ridge import ridge_evaluate


class RidgeTests(unittest.TestCase):
    def test_closed_form(self):
        r = ridge_evaluate([[-1],[0],[1]],[-1,1,3],[[2],[3]],[5,7],2)
        self.assertAlmostEqual(r['intercept'],1)
        self.assertAlmostEqual(r['weights'][0],1)
        self.assertAlmostEqual(r['predictions'][0],3)
        self.assertAlmostEqual(r['test_metrics']['rmse'],math.sqrt(6.5))

    def test_constant_and_collinear(self):
        r = ridge_evaluate([[1,1],[2,2],[3,3]],[5,5,5],[[4,4]],[5],1)
        self.assertAlmostEqual(r['predictions'][0],5)
        self.assertIsNone(r['test_metrics']['r2'])
        self.assertAlmostEqual(r['weights'][0],0)

    def test_regularization(self):
        a,y = [[-2],[-1],[1],[2]],[-4,-2,2,4]
        lo = ridge_evaluate(a,y,[[3]],[6],.01)
        hi = ridge_evaluate(a,y,[[3]],[6],100)
        self.assertLess(abs(hi['weights'][0]),abs(lo['weights'][0]))
        self.assertLess(lo['test_metrics']['rmse'],lo['baseline_test_metrics']['rmse'])

    def test_no_test_target_leakage(self):
        a,y,b = [[1],[2],[3]],[3,5,7],[[4],[5]]
        first = ridge_evaluate(a,y,b,[9,11])
        second = ridge_evaluate(a,y,b,[0,0])
        self.assertEqual(first['weights'],second['weights'])
        self.assertEqual(first['predictions'],second['predictions'])

    def test_reference_stationarity(self):
        rng = random.Random(75)
        for _ in range(40):
            a = [[rng.uniform(-3,3) for _ in range(3)] for _ in range(12)]
            y = [rng.uniform(-4,4) for _ in a]
            alpha = rng.uniform(.1,5)
            r = ridge_evaluate(a,y,a,y,alpha)
            w,b = r['weights'],r['intercept']
            residuals = [b+math.fsum(x*t for x,t in zip(row,w))-v for row,v in zip(a,y)]
            self.assertAlmostEqual(math.fsum(residuals),0,places=10)
            for j in range(3):
                self.assertAlmostEqual(math.fsum(row[j]*e for row,e in zip(a,residuals))+alpha*w[j],0,places=10)

    def test_limits_and_immutability(self):
        a,y,b,z = [[i,1] for i in range(112)],list(range(112)),[[2,1]],[2]
        before = copy.deepcopy((a,y,b,z))
        ridge_evaluate(a,y,b,z)
        self.assertEqual((a,y,b,z),before)
        for args in (([[1]],[1],[[2]],[2]),([[1],[2]],[1,2],[[2,3]],[2]),([[1],[2]],[1,2],[[2]],[True]),([[1],[2]],[1,2],[[2]],[2],0),([[1],[2]],[1,2],[[2]],[2],float('nan')),([[1]]*113,[1]*113,[[1]],[1])):
            with self.assertRaises(ValueError): ridge_evaluate(*args)

import math
import random
import statistics
import unittest
from omega_scaled_ridge import scaled_ridge_evaluate
from omega_model_selection import ridge_select


class ScaledRidgeTests(unittest.TestCase):
    def test_training_statistics(self):
        r = scaled_ridge_evaluate([[1,9],[2,9],[3,9]],[2,4,6],[[100,500]],[0])
        self.assertEqual(r['feature_means'],[2,9])
        self.assertAlmostEqual(r['feature_scales'][0],math.sqrt(2/3))
        self.assertEqual(r['constant_features'],[1])
        self.assertAlmostEqual(r['weights'][1],0)

    def test_unit_invariance(self):
        a = [[i,i*i] for i in range(1,11)]
        y = [3*x+z for x,z in a]
        b = [[11,121],[12,144]]
        r = scaled_ridge_evaluate(a,y,b,[154,180],.1)
        units = lambda rows: [[1000*x+20,z/100] for x,z in rows]
        s = scaled_ridge_evaluate(units(a),y,units(b),[154,180],.1)
        for p,q in zip(r['predictions'],s['predictions']):
            self.assertAlmostEqual(p,q,places=10)

    def test_fold_reference(self):
        a = [[i,i*i] for i in range(1,12)]
        y = [2*x+z for x,z in a]
        r = ridge_select(a,y,[[12,144]],[168],[.1,1],3,76,True)
        order = list(range(len(a)))
        random.Random(76).shuffle(order)
        for score in r['candidates']:
            errors = []
            for k in range(3):
                valid = order[k::3]
                fit = [i for i in range(len(a)) if i not in valid]
                m = scaled_ridge_evaluate([a[i] for i in fit],[y[i] for i in fit],
                                          [a[i] for i in valid],[y[i] for i in valid],score['alpha'])
                errors.extend((p-y[i])**2 for p,i in zip(m['predictions'],valid))
                self.assertEqual(m['feature_means'],[statistics.mean(a[i][j] for i in fit) for j in range(2)])
            self.assertAlmostEqual(score['cv_rmse'],math.sqrt(sum(errors)/len(a)),places=12)
        self.assertEqual(r['evaluation']['feature_means'],[statistics.mean(c) for c in zip(*a)])

    def test_holdout_isolation(self):
        a,y = [[i] for i in range(8)],list(range(8))
        r = ridge_select(a,y,[[9]],[9],standardize=True)
        s = ridge_select(a,y,[[100]],[0],standardize=True)
        self.assertEqual(r['candidates'],s['candidates'])
        self.assertEqual(r['selected_alpha'],s['selected_alpha'])
        self.assertEqual(r['evaluation']['weights'],s['evaluation']['weights'])

    def test_constant_features(self):
        r = scaled_ridge_evaluate([[5],[5]],[2,4],[[100]],[3])
        self.assertAlmostEqual(r['predictions'][0],3)
        self.assertEqual(r['feature_scales'],[0])

    def test_invalid(self):
        with self.assertRaises(ValueError):
            ridge_select([[1],[2],[3],[4]],[1,2,3,4],[[5]],[5],standardize=1)
        with self.assertRaises(ValueError):
            scaled_ridge_evaluate([[0],[1e-12]],[1,2],[[1e6]],[3])
        with self.assertRaises(ValueError):
            scaled_ridge_evaluate([[True],[2]],[1,2],[[3]],[3])

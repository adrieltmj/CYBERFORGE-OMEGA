import math
import random
import unittest
from omega_model_selection import ridge_select
from omega_ridge import ridge_evaluate


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.a = [[i] for i in range(11)]
        self.y = [2*i+1 for i in range(11)]
        self.b = [[12],[13]]
        self.z = [25,27]

    def test_select_and_refit(self):
        r = ridge_select(self.a,self.y,self.b,self.z,[10,.01,1])
        self.assertEqual(r['selected_alpha'],.01)
        self.assertEqual(r['evaluation'],ridge_evaluate(self.a,self.y,self.b,self.z,.01))

    def test_reproducibility_and_order(self):
        a = ridge_select(self.a,self.y,self.b,self.z,[1,.1],3,12)
        b = ridge_select(self.a,self.y,self.b,self.z,[.1,1],3,12)
        self.assertEqual(a,b)
        self.assertEqual(a['fold_sizes'],[4,4,3])

    def test_heldout_target_isolation(self):
        a = ridge_select(self.a,self.y,self.b,self.z)
        b = ridge_select(self.a,self.y,self.b,[0,0])
        self.assertEqual(a['candidates'],b['candidates'])
        self.assertEqual(a['selected_alpha'],b['selected_alpha'])
        self.assertEqual(a['evaluation']['predictions'],b['evaluation']['predictions'])

    def test_pooled_reference(self):
        n = len(self.a)
        order = list(range(n))
        random.Random(76).shuffle(order)
        r = ridge_select(self.a,self.y,self.b,self.z,[.5],4)
        terms = []
        for i in range(4):
            valid = order[i::4]
            fit = [j for j in range(n) if j not in valid]
            model = ridge_evaluate([self.a[j] for j in fit],[self.y[j] for j in fit],
                                   [self.a[j] for j in valid],[self.y[j] for j in valid],.5)
            terms += [(v-self.y[j])**2 for v,j in zip(model['predictions'],valid)]
        self.assertAlmostEqual(r['selected_cv_rmse'],math.sqrt(sum(terms)/n),places=14)

    def test_minimum_rows(self):
        r = ridge_select([[1],[2],[3],[4]],[1,2,3,4],[[5]],[5],[1],4)
        self.assertEqual(r['fold_sizes'],[1]*4)

    def test_invalid_options(self):
        for alphas,folds,seed in (([],4,76),([1,1],4,76),([True],4,76),([0],4,76),([float('nan')],4,76),([1],True,76),([1],6,76),([1],4,-1),([1]*7,4,76)):
            with self.assertRaises(ValueError):
                ridge_select(self.a,self.y,self.b,self.z,alphas,folds,seed)
        with self.assertRaises(ValueError):
            ridge_select([[1],[2],[3]],[1,2,3],self.b,self.z)

import math
import unittest
from omega_model_selection import ridge_select
from omega_scaled_ridge import scaled_ridge_evaluate


class ForwardTests(unittest.TestCase):
    def setUp(self):
        self.a = [[i, i*i] for i in range(1,15)]
        self.y = [2*x+z for x,z in self.a]
        self.b = [[15,225],[16,256]]
        self.z = [255,288]

    def test_expanding_reference(self):
        r = ridge_select(self.a,self.y,self.b,self.z,[.1,1],3,standardize=True,split_strategy='forward')
        self.assertEqual(r['training_fold_sizes'],[3,7,11])
        self.assertEqual(r['fold_sizes'],[4,4,3])
        self.assertEqual(r['validation_count'],11)
        for candidate in r['candidates']:
            errors = []
            for start,end in ((3,7),(7,11),(11,14)):
                m = scaled_ridge_evaluate(self.a[:start],self.y[:start],self.a[start:end],self.y[start:end],candidate['alpha'])
                errors.extend((p-y)**2 for p,y in zip(m['predictions'],self.y[start:end]))
            self.assertAlmostEqual(candidate['cv_rmse'],math.sqrt(sum(errors)/11),places=12)

    def test_seed_and_holdout_isolation(self):
        r = ridge_select(self.a,self.y,self.b,self.z,seed=1,split_strategy='forward')
        s = ridge_select(self.a,self.y,self.b,[0,0],seed=99,split_strategy='forward')
        self.assertEqual(r['candidates'],s['candidates'])
        self.assertEqual(r['evaluation']['predictions'],s['evaluation']['predictions'])
        self.assertIsNone(r['seed'])
        self.assertFalse(r['chronology_verified'])

    def test_default_unchanged(self):
        self.assertEqual(ridge_select(self.a,self.y,self.b,self.z),ridge_select(self.a,self.y,self.b,self.z,split_strategy='kfold'))

    def test_minimum(self):
        r = ridge_select([[1],[2],[3],[4]],[1,2,3,4],[[5]],[5],[1],2,split_strategy='forward')
        self.assertEqual(r['training_fold_sizes'],[2,3])
        self.assertEqual(r['fold_sizes'],[1,1])

    def test_invalid(self):
        for strategy in ('unknown',None,True):
            with self.assertRaises(ValueError):
                ridge_select(self.a,self.y,self.b,self.z,split_strategy=strategy)
        with self.assertRaises(ValueError):
            ridge_select([[1],[2],[3],[4]],[1,2,3,4],[[5]],[5],folds=3,split_strategy='forward')

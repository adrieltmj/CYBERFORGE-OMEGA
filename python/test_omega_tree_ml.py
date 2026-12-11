import copy
import unittest
from omega_tree_ml import tree_classify, forest_classify
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report

ARGS = ([[-3],[-2],[-1],[1],[2],[3]], [0,0,0,1,1,1],
        [[-1.5],[1.5]], [0,1])


class TreeMLTests(unittest.TestCase):
    def test_analytic_tree(self):
        r = tree_classify(*ARGS)
        self.assertEqual(r['predictions'],[0,1])
        self.assertEqual(r['confusion_matrix'],[[1,0],[0,1]])
        self.assertEqual(r['tree']['threshold'],0)
        self.assertEqual(r['test_accuracy'],1)
        self.assertEqual(r['baseline_test_accuracy'],.5)
        self.assertEqual(r['feature_split_counts'],[1])

    def test_forest_reproducibility(self):
        original = copy.deepcopy(ARGS)
        r = forest_classify(*ARGS,trees=16,seed=11)
        self.assertEqual(r,forest_classify(*ARGS,trees=16,seed=11))
        self.assertEqual(r['tree_count'],16)
        for votes in r['vote_fractions']:
            self.assertAlmostEqual(sum(votes),1)
        self.assertFalse(r['probabilities_calibrated'])
        self.assertEqual(original,ARGS)

    def test_ties_and_minimum_leaf(self):
        r = tree_classify(*ARGS,min_leaf=4)
        self.assertEqual(r['predictions'],[0,0])
        self.assertNotIn('feature',r['tree'])

    def test_multiclass(self):
        r = tree_classify([[0],[2],[4]],[0,2,4],[[.2],[2.2],[4.2]],[0,2,4])
        self.assertEqual(r['predictions'],[0,2,4])
        self.assertEqual(r['classes'],[0,2,4])

    def test_invalid_and_overlap(self):
        for fn in (tree_classify,forest_classify):
            for args in (([[0],[1]],[0,1],[[1]],[1]),
                         ([[0],[1]],[0,1],[[2]],[2]),
                         ([[0],[1]],[0,0],[[2]],[0]),
                         ([[0],[True]],[0,1],[[2]],[1])):
                with self.subTest(fn=fn.__name__,args=args), self.assertRaises(ValueError):
                    fn(*args)
        for kw in ({'trees':17},{'max_depth':6},{'seed':True},{'max_features':2}):
            with self.assertRaises(ValueError):
                forest_classify(*ARGS,**kw)

    def test_catalogue_and_integrity(self):
        names = {'tree_classify','forest_classify'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations']
                    if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples},names)
        for example in examples:
            r = run_plan([example],budget=CREDITS[example['operation']])
            self.assertTrue(verify_report(r))
            self.assertEqual(r['report']['results'][0]['status'],'ok')

import math
import unittest
from omega_ai_evaluation import classification_report, dense_explain
from omega_knowledge import export_model
from prometheus_deep import DenseNetwork
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report


class AIEvaluationTests(unittest.TestCase):
    def test_analytic_metrics(self):
        r = classification_report([0,1],[[.85,.15],[.65,.35]],bins=5)
        self.assertEqual(r['confusion_matrix'],[[1,0],[1,0]])
        self.assertEqual(r['accuracy'],.5)
        self.assertAlmostEqual(r['macro_f1'],1/3)
        self.assertAlmostEqual(r['balanced_accuracy'],.5)
        self.assertAlmostEqual(r['brier'],.445)
        self.assertAlmostEqual(r['log_loss'],-math.log(.85*.35)/2)
        self.assertAlmostEqual(r['ece'],.4)
        self.assertEqual(r['error_indices'],[1])

    def test_absent_classes_and_abstention(self):
        r = classification_report([0],[[1.,0.,0.]],confidence_threshold=1)
        self.assertEqual(r['macro_f1'],1)
        self.assertIsNone(r['per_class'][2]['f1'])
        r = classification_report([0],[[.5,.5]],confidence_threshold=.9)
        self.assertEqual(r['coverage'],0)
        self.assertIsNone(r['selected_accuracy'])
        r = classification_report([1],[[1.,0.]])
        self.assertAlmostEqual(r['log_loss'],-math.log(1e-15))

    def test_invalid_probabilities(self):
        for labels,p in (([0],[[.2,.2]]),([True],[[.5,.5]]),
                         ([0],[[float('nan'),0]]),([2],[[.5,.5]])):
            with self.assertRaises(ValueError):
                classification_report(labels,p)

    def test_shapley_dummy_feature(self):
        model = DenseNetwork([2,2])
        model.parameters = [-1.,1.,0.,0.,0.,0.]
        r = dense_explain(export_model(model),[1,7],[0,0],target_class=1)
        self.assertAlmostEqual(r['probability'],1/(1+math.exp(-2)))
        self.assertAlmostEqual(r['contributions'][0],r['probability']-.5)
        self.assertEqual(r['contributions'][1],0)
        self.assertEqual(r['coalitions_evaluated'],4)
        self.assertLessEqual(r['additivity_residual'],1e-12)

    def test_shapley_symmetry_and_limits(self):
        model = DenseNetwork([2,2])
        model.parameters = [-1.,1.,-1.,1.,0.,0.]
        state = export_model(model)
        r = dense_explain(state,[1,1],[0,0])
        self.assertAlmostEqual(*r['contributions'])
        self.assertEqual(r,dense_explain(state,[1,1],[0,0]))
        with self.assertRaises(ValueError):
            dense_explain(state,[1,1],[0,0],target_class=True)
        with self.assertRaises(ValueError):
            dense_explain(export_model(DenseNetwork([9,2])),[0]*9,[0]*9)

    def test_catalogue_and_report(self):
        names = {'classification_report','dense_explain'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations']
                    if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples},names)
        for example in examples:
            r = run_plan([example],budget=CREDITS[example['operation']])
            self.assertTrue(verify_report(r))
            self.assertEqual(r['report']['results'][0]['status'],'ok')

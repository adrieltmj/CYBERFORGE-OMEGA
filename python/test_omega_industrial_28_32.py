import copy
import hashlib
import unittest
from unittest.mock import Mock,patch
from prometheus_deep import DenseNetwork
from omega_model_assessment import evaluate_model,promotion_preview
from omega_verified_knowledge import verified_search
from omega_creation import design_goal,skills_catalog
from omega_oracle import audit_report
from omega_workbench import run_plan,canonical

class IndustrialLearningTests(unittest.TestCase):
    def test_independent_inference_and_class_metrics(self):
        model=DenseNetwork([1,2])
        model.parameters=[-1.,1.,0.,0.]
        before=model.parameters[:]
        r=evaluate_model(model,[[-1],[1]],[0,1])
        self.assertEqual(r['accuracy'],1)
        self.assertEqual(r['confusion_matrix'],[[1,0],[0,1]])
        self.assertEqual(r['macro_recall_observed_classes'],1)
        self.assertEqual(model.parameters,before)
        self.assertFalse(evaluate_model(model,[[1]],[1])['all_classes_observed'])
    def test_invalid_evaluation_and_disagreement(self):
        model=DenseNetwork([1,2])
        with self.assertRaises(ValueError): evaluate_model(model,[[1],[1]],[0,1])
        with patch.object(model,'predict',return_value=[2.,-1.]):
            with self.assertRaises(ValueError): evaluate_model(model,[[1]],[1])
    def test_promotion_preview_no_mutation(self):
        a,b=DenseNetwork([1,2]),DenseNetwork([1,2])
        a.parameters=[0.,0.,0.,0.];b.parameters=[-1.,1.,0.,0.]
        registry=Mock();registry.load.side_effect={'a':a,'b':b}.__getitem__
        r=promotion_preview(registry,'a','b',[[-1],[1]],[0,1])
        self.assertTrue(r['eligible_for_user_review'])
        self.assertFalse(r['promoted'])
        self.assertFalse(r['weights_updated'])
        registry.remove.assert_not_called()
        self.assertFalse(promotion_preview(registry,'a','b',[[1]],[1])['eligible_for_user_review'])
    def test_new_creation_skills(self):
        keys={'exact_integral','root_enclosure','sqrt_enclosure','oscillator_reference'}
        for skill in skills_catalog()['skills']:
            if skill['id'] not in keys: continue
            with patch('omega_workbench._run_validated_plan') as solver:
                d=design_goal(skill['id'],skill['example'])
                solver.assert_not_called()
            self.assertFalse(d['executed'])
            self.assertTrue(audit_report(run_plan(d['plan']))['all_operations_checked_and_pass'])
    def test_verified_knowledge_excludes_forgery_and_deduplicates(self):
        plan=[dict(id='a',operation='dot',parameters=dict(left=[2],right=[3]))]
        correct=run_plan(plan);false=copy.deepcopy(correct)
        false['report']['results'][0]['result']['dot']=0
        false['sha256']=hashlib.sha256(canonical(false['report']).encode()).hexdigest()
        store=Mock();store.history.return_value=[correct,correct,false]
        result=verified_search(store,'dot')
        self.assertEqual(result['audited_reports'],2)
        self.assertEqual(len(result['matches']),1)
        self.assertEqual(result['matches'][0]['report_sha256'],correct['sha256'])
    def test_search_bounds(self):
        store=Mock()
        store.history.return_value=[run_plan([dict(id='a',operation='dot',parameters=dict(left=[i],right=[3]))]) for i in range(12)]
        r=verified_search(store,'dot',16)
        self.assertEqual(r['audited_reports'],8)
        self.assertEqual(len(r['matches']),8)
        with self.assertRaises(ValueError): verified_search(store,'unsupported')

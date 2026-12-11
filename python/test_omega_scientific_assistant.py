import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from omega_creation import design_goal
from omega_scientific_assistant import diagnose_goal,compare_designs,review_design,ScientificMemory
from omega_workbench import run_plan,canonical
from test_omega_release import running

GOAL='linear_model'
PARAMS=dict(matrix=[[2,1],[1,3]],rhs=[1,1],arithmetic='exact')

class ScientificAssistantTests(unittest.TestCase):
    def test_diagnose_missing_and_unknown(self):
        result=diagnose_goal(GOAL,dict(rhs=[1],extra=True))
        self.assertEqual(result['missing'],['matrix'])
        self.assertEqual(result['unknown'],['extra'])
        self.assertFalse(result['ready'])
        self.assertFalse(diagnose_goal(GOAL,PARAMS,budget=1)['ready'])
    def test_compare_without_solver(self):
        with patch('omega_workbench._run_validated_plan') as solver:
            r=compare_designs(GOAL,[PARAMS,dict(PARAMS,arithmetic='float')])
            solver.assert_not_called()
        self.assertFalse(r['executed'])
        self.assertIsNone(r['selected_variant'])
        self.assertEqual(r['variants'][0]['plan'][0]['operation'],'rational_linear_system')
        self.assertEqual(r['variants'][1]['plan'][0]['operation'],'linear_system')
        with self.assertRaises(ValueError): compare_designs(GOAL,[PARAMS,PARAMS])
    def test_exact_design_binding(self):
        report=run_plan(design_goal(GOAL,PARAMS)['plan'])
        self.assertTrue(review_design(GOAL,PARAMS,report)['eligible_for_memory'])
        with self.assertRaises(ValueError): review_design(GOAL,dict(PARAMS,rhs=[2,2]),report)
    def test_tampered_numeric_report_rejected_even_with_new_hash(self):
        report=run_plan(design_goal(GOAL,PARAMS)['plan'])
        report['report']['results'][0]['result']['solution']=['0','0']
        report['sha256']=hashlib.sha256(canonical(report['report']).encode()).hexdigest()
        self.assertFalse(review_design(GOAL,PARAMS,report)['eligible_for_memory'])
    def test_unsupported_claim_not_learned(self):
        p=dict(frequencies=[4],amplitudes=[1],sample_rate=64,count=64)
        report=run_plan(design_goal('signal_lab',p)['plan'])
        self.assertFalse(ScientificMemory().observe('signal_lab',p,report)['recorded'])
    def test_dedup_exact_scope_clear(self):
        m=ScientificMemory()
        report=run_plan(design_goal(GOAL,PARAMS)['plan'])
        self.assertTrue(m.observe(GOAL,PARAMS,report)['recorded'])
        self.assertFalse(m.observe(GOAL,PARAMS,report)['recorded'])
        self.assertEqual(len(m.recall(GOAL,PARAMS)['observations']),1)
        self.assertFalse(m.recall(GOAL,dict(PARAMS,rhs=[2,2]))['observed_before'])
        self.assertFalse(m.recall(GOAL,PARAMS)['model_updated'])
        with self.assertRaises(ValueError): m.clear(False)
        self.assertEqual(m.clear(True)['removed'],1)
    def test_http_review_and_observe(self):
        with tempfile.TemporaryDirectory() as tmp:
            with running(Path(tmp)/'db') as req:
                self.assertTrue(req('/api/creation/diagnose',dict(goal=GOAL,parameters=PARAMS))['ready'])
                plan=design_goal(GOAL,PARAMS)['plan']
                report=req('/api/plan',plan)
                payload=dict(goal=GOAL,parameters=PARAMS,report_sha256=report['sha256'],criteria=None)
                self.assertTrue(req('/api/creation/review',payload)['eligible_for_memory'])
                self.assertTrue(req('/api/creation/observe',payload)['recorded'])
                self.assertTrue(req('/api/creation/recall',dict(goal=GOAL,parameters=PARAMS))['observed_before'])

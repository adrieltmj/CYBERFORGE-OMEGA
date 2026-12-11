import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from omega_creation import design_goal,skills_catalog
from omega_operations import OPERATIONS
from omega_resources import PlanBudgetError
from omega_workbench import canonical,run_plan,verify_report
from test_omega_release import running


class CreationTests(unittest.TestCase):
    def test_examples_and_provenance(self):
        skills=skills_catalog()['skills']
        self.assertEqual(len(skills),13)
        for skill in skills:
            with self.subTest(skill=skill['id']):
                with patch('omega_workbench._run_validated_plan') as run:
                    d=design_goal(skill['id'],skill['example'])
                    run.assert_not_called()
                self.assertFalse(d['executed'])
                self.assertEqual(d,design_goal(skill['id'],skill['example']))
                self.assertTrue(all(b['operation'] in OPERATIONS for b in d['plan']))
                unsigned={k:v for k,v in d.items() if k!='sha256'}
                self.assertEqual(d['sha256'],hashlib.sha256(canonical(unsigned).encode()).hexdigest())
                r=run_plan(d['plan'])
                self.assertTrue(verify_report(r))
                self.assertTrue(all(b['status']=='ok' for b in r['report']['results']))

    def test_method_selection(self):
        d=design_goal('linear_model',dict(matrix=[[2,1],[1,3]],rhs=[1,1],arithmetic='exact'))
        self.assertEqual(d['plan'][0]['operation'],'rational_linear_system')
        d=design_goal('linear_model',dict(matrix=[[2,1],[1,3]],rhs=[1,1]))
        self.assertEqual(d['plan'][0]['operation'],'linear_system')
        d=design_goal('linear_model',dict(matrix=[[1,0],[1,1],[1,2]],rhs=[1,3,5]))
        self.assertEqual(d['plan'][0]['operation'],'least_squares_qr')

    def test_signal_workflow(self):
        d=design_goal('signal_lab',dict(frequencies=[4],amplitudes=[1],sample_rate=64,count=64))
        self.assertEqual(d['analysis']['dependency_depth'],2)
        r=run_plan(d['plan'])['report']['results']
        self.assertEqual(r[-1]['result']['peak_frequency_hz'],4)
        self.assertAlmostEqual(r[-1]['result']['peak_amplitude'],1,places=12)

    def test_filter_workflow(self):
        d=design_goal('filter_design',dict(cutoff_hz=10,sample_rate=100,taps=31))
        r=run_plan(d['plan'])['report']['results']
        self.assertEqual(d['analysis']['dependency_depth'],3)
        self.assertAlmostEqual(r[2]['result']['amplitude'][0]*128,1.,places=10)

    def test_rejections(self):
        with self.assertRaises(ValueError): design_goal('unknown',{})
        with self.assertRaises(ValueError): design_goal('interpolate',dict(points=[[0,1],[0,2]]))
        with self.assertRaises(ValueError): design_goal('sample_study',dict(values=[1,2],extra=True))
        with self.assertRaises(ValueError): design_goal('signal_lab',dict(frequencies=[32],amplitudes=[1],sample_rate=64,count=64))
        with self.assertRaises(ValueError): design_goal('signal_lab',dict(frequencies=[4],amplitudes=[1],sample_rate=64,count=256))
        with self.assertRaises(PlanBudgetError): design_goal('sample_study',dict(values=[1,2]),budget=1)

    def test_http_preview_is_read_only(self):
        with tempfile.TemporaryDirectory() as d:
            with running(Path(d)/'db') as req:
                catalog=req('/api/creation/skills')
                self.assertEqual(catalog['schema'],1)
                p=req('/api/creation/design',dict(goal='interpolate',parameters=dict(points=[[0,1],[1,3],[2,7]])))
                self.assertFalse(p['executed'])
                self.assertEqual(req('/api/plans'),[])
                self.assertEqual(req('/api/events')['events'],[])
                r=req('/api/plan',p['plan'])
                self.assertEqual(r['report']['results'][0]['result']['coefficients'],['1','1','1'])

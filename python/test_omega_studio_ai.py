import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from omega_studio_ai import prepare_ai_plan
from omega_workbench import verify_report
from test_omega_release import running


class AIStudioTests(unittest.TestCase):
    def test_scope_and_budget(self):
        params={'labels':[0,1],'probabilities':[[.8,.2],[.3,.7]]}
        self.assertEqual(prepare_ai_plan('classification_report',params,None)[0]['operation'],'classification_report')
        with self.assertRaises(ValueError):
            prepare_ai_plan('classification_report',params,None,budget=1)
        with self.assertRaises(ValueError):
            prepare_ai_plan('dot',{'left':[1],'right':[1]},None)
        with self.assertRaises(ValueError):
            prepare_ai_plan('classification_report',params,None,model_id='bad')

    def test_evaluation_report(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            r=req('/api/ai-studio/run',{'operation':'classification_report',
                    'parameters':{'labels':[0,1],'probabilities':[[.8,.2],[.3,.7]]}})
            self.assertTrue(verify_report(r))
            row=r['report']['results'][0]
            self.assertEqual(row['status'],'ok')
            self.assertEqual(row['result']['confusion_matrix'],[[1,0],[0,1]])
            self.assertEqual(req('/api/audit')['report_counts']['plan'],1)

    def test_registry_inference_and_explanation(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            example=next(o['example'] for m in req('/api/catalog')['modules']
                        for o in m['operations'] if o['name']=='dense_train_controlled')
            r=req('/api/ai-studio/run',{'operation':example['operation'],'parameters':example['parameters']})
            self.assertEqual(r['report']['results'][0]['status'],'ok')
            key=req('/api/registry/pin',{'report_sha256':r['sha256'],'operation_id':'ai-studio'})['id']
            p=req('/api/ai-studio/run',{'operation':'dense_inference','parameters':{'rows':[[1]]},'model_id':key})
            self.assertEqual(p['report']['results'][0]['status'],'ok')
            e=req('/api/ai-studio/run',{'operation':'dense_explain','parameters':{'row':[1],'baseline':[0]},'model_id':key})
            self.assertEqual(e['report']['results'][0]['status'],'ok')
            self.assertEqual(len(e['report']['results'][0]['result']['contributions']),1)

    def test_invalid_requests(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            for p in ({'operation':'dot','parameters':{'left':[1],'right':[1]}},
                      {'operation':'dense_inference','parameters':{'rows':[[1]]},'model_id':'0'*64},
                      {'operation':'dense_explain','parameters':{'model':{},'row':[1],'baseline':[0]},'model_id':'0'*64},
                      {'operation':'classification_report','parameters':{},'extra':True}):
                with self.assertRaises(HTTPError):
                    req('/api/ai-studio/run',p)
            self.assertEqual(req('/api/audit')['report_counts']['plan'],0)

    def test_page(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            page=req('/ai-studio')
            self.assertIn(b'/api/ai-studio/run',page)
            self.assertIn(b'/api/registry/pin',page)
            self.assertNotIn(b'innerHTML',page)
            self.assertIn(b'href="/ai-studio"',req('/studio'))

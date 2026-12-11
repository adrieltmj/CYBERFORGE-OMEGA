import copy
import unittest
from omega_ai_contract import ai_dataset_audit, ai_capabilities
from omega_operations import OPERATIONS
from omega_workbench import run_plan, verify_report
from omega_catalog import catalog
from test_omega_release import running
from pathlib import Path
import tempfile


class AIContractTests(unittest.TestCase):
    def test_clean_and_stable_fingerprints(self):
        args = ([[1,2],[2,3]], [1,2], [[3,4]], [3])
        original = copy.deepcopy(args)
        r = ai_dataset_audit(*args)
        self.assertFalse(r['review_required'])
        self.assertFalse(r['independence_verified'])
        self.assertFalse(r['training_performed'])
        self.assertEqual(r, ai_dataset_audit(*args))
        self.assertNotEqual(r['train_sha256'], r['test_sha256'])
        self.assertEqual(args, original)

    def test_duplicates_overlap_and_constant(self):
        r = ai_dataset_audit([[0,2],[-0.0,2],[1,2]], [1,2,3],
                             [[0,2],[0,2],[2,2]], [1,2,3])
        self.assertEqual(r['train_duplicate_count'],1)
        self.assertEqual(r['test_duplicate_count'],1)
        self.assertEqual(r['overlap_unique_count'],1)
        self.assertEqual(r['overlap_test_row_count'],2)
        self.assertEqual(r['constant_training_features'],[1])
        self.assertTrue(r['review_required'])

    def test_classification(self):
        r = ai_dataset_audit([[1],[2]],[0,0],[[3],[4]],[0,2],task='classification')
        self.assertEqual(r['train_class_counts'],[[0,2]])
        self.assertEqual(r['unseen_test_classes'],[2])
        self.assertIn('single_training_class',r['issues'])
        self.assertTrue(r['review_required'])

    def test_invalid(self):
        for args in (([],[],[[1]],[1]), ([[1],[2,3]],[1,2],[[1]],[1]),
                     ([[1]],[1],[[1,2]],[1]), ([[True]],[1],[[1]],[1]),
                     ([[float('nan')]],[1],[[1]],[1]), ([[1]],[1],[[1]],[])):
            with self.subTest(args=args), self.assertRaises(ValueError):
                ai_dataset_audit(*args)
        with self.assertRaises(ValueError):
            ai_dataset_audit([[1]],[True],[[2]],[0],task='classification')

    def test_catalogue_and_plan(self):
        example = next(o['example'] for m in catalog()['modules']
                       for o in m['operations'] if o['name']=='ai_dataset_audit')
        report = run_plan([example],budget=4)
        self.assertTrue(verify_report(report))
        self.assertEqual(report['report']['results'][0]['status'],'ok')

    def test_readonly_http_inventory(self):
        expected = {name for name,(module,_) in OPERATIONS.items() if module=='PROMETHEUS'}
        report = ai_capabilities()
        self.assertEqual({x['name'] for x in report['operations']},expected)
        self.assertFalse(report['gpu_training_verified'])
        with tempfile.TemporaryDirectory() as tmp, running(Path(tmp)/'db') as req:
            self.assertEqual(req('/api/ai/capabilities'),report)

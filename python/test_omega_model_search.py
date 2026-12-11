import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from omega_model_search import dense_model_search,prepare_search
from omega_creation import design_goal
from omega_catalog import EXAMPLES
from omega_knowledge import restore_model
from omega_workbench import run_plan,verify_report
from omega_control import ReportStore
from omega_registry import ModelRegistry


class ModelSearchTests(unittest.TestCase):
    def fixture(self):
        import copy
        return copy.deepcopy(EXAMPLES['dense_model_search'])

    def test_selection_and_reproducibility(self):
        p=self.fixture()
        r=dense_model_search(**p)
        self.assertEqual(r,dense_model_search(**p))
        scores=r['candidates']
        self.assertEqual(r['selected_candidate'],min(range(len(scores)),key=lambda i:(scores[i]['validation']['cross_entropy'],scores[i]['parameter_count'],i)))
        for c in scores:
            history=c['validation_loss_history']
            self.assertEqual(c['best_epoch'],history.index(min(history)))
            self.assertEqual(c['validation']['cross_entropy'],min(history))
            self.assertEqual(len(history),c['epochs_run']+1)
        self.assertEqual(sum(map(sum,r['test']['confusion_matrix'])),len(p['test_rows']))
        self.assertEqual(len(restore_model(r['model']).predict([1])),2)

    def test_test_labels_do_not_influence_training(self):
        p=self.fixture()
        a=dense_model_search(**p)
        p['test_labels']=[1,0]
        b=dense_model_search(**p)
        self.assertEqual(a['model'],b['model'])
        self.assertEqual(a['candidates'],b['candidates'])
        self.assertEqual(a['selected_candidate'],b['selected_candidate'])
        self.assertNotEqual(a['data_fingerprints']['test'],b['data_fingerprints']['test'])

    def test_invalid_inputs(self):
        p=self.fixture();p['validation_rows']=p['train_rows'][:2]
        with self.assertRaises(ValueError): prepare_search(**p)
        p=self.fixture();p['candidates']=[p['candidates'][0]]*2
        with self.assertRaises(ValueError): prepare_search(**p)
        p=self.fixture();p['train_labels']=[0]*4
        with self.assertRaises(ValueError): prepare_search(**p)
        p=self.fixture();p['candidates']=[dict(widths=[1,16,16,16,2],rate=.05)]
        p['epochs']=100
        with self.assertRaises(ValueError): prepare_search(**p)

    def test_creation_preview_and_registry(self):
        p=self.fixture()
        with patch('prometheus_deep.DenseNetwork._graph') as graph:
            design=design_goal('classifier_design',p)
            graph.assert_not_called()
        self.assertFalse(design['executed'])
        r=run_plan(design['plan'])
        self.assertTrue(verify_report(r))
        out=r['report']['results'][0]['result']
        with tempfile.TemporaryDirectory() as d:
            store=ReportStore(Path(d)/'db');store.save('plan',r)
            registry=ModelRegistry(store)
            key=registry.pin(r['sha256'],'train_select')['id']
            self.assertEqual(key,out['model']['sha256'])
            self.assertEqual(registry.predict(key,[[1]])['probabilities'],[restore_model(out['model']).predict([1])])

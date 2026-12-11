import copy
import unittest
from omega_dense_control import dense_train_controlled
from omega_knowledge import restore_model
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report
from omega_operations import CREDITS

ARGS = ([1,3,2], [[-2],[-1],[1],[2]],[0,0,1,1],
        [[-1.5],[1.5]],[0,1], [[-2.5],[2.5]],[0,1])


class ControlledDenseTests(unittest.TestCase):
    def test_selection_and_restore(self):
        original = copy.deepcopy(ARGS)
        r = dense_train_controlled(*ARGS,epochs=10,seed=5)
        self.assertEqual(r,dense_train_controlled(*ARGS,epochs=10,seed=5))
        self.assertEqual(ARGS,original)
        history = r['validation_history']
        best = min(history,key=lambda h:(h['validation_cross_entropy'],h['epoch']))
        self.assertEqual(r['best_epoch'],best['epoch'])
        self.assertAlmostEqual(r['validation']['cross_entropy'],best['validation_cross_entropy'])
        model = restore_model(r['model'])
        self.assertEqual(r['test']['predictions'],
                         [max(range(2),key=model.predict(row).__getitem__) for row in ARGS[-2]])

    def test_test_labels_do_not_select_model(self):
        a = dense_train_controlled(*ARGS,epochs=5)
        b = dense_train_controlled(*ARGS[:-1],[1,0],epochs=5)
        self.assertEqual(a['model'],b['model'])
        self.assertEqual(a['validation_history'],b['validation_history'])
        self.assertNotEqual(a['test_sha256'],b['test_sha256'])

    def test_patience_and_gradient_clipping(self):
        r = dense_train_controlled(*ARGS,epochs=20,rate=1e-6,
                                   patience=2,min_delta=1,clip_norm=1e-6)
        self.assertEqual(r['epochs_completed'],2)
        self.assertEqual(r['reason'],'validation_patience')
        self.assertGreater(r['clipped_steps'],0)
        self.assertLessEqual(r['clipped_steps'],r['optimizer_steps'])

    def test_invalid_and_overlap(self):
        for kw in ({'epochs':0},{'patience':True},{'clip_norm':0},
                   {'l2':float('nan')},{'rate':0},{'seed':True}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                dense_train_controlled(*ARGS,**kw)
        with self.assertRaises(ValueError):
            dense_train_controlled(*ARGS[:-2],ARGS[1],ARGS[2])
        with self.assertRaises(ValueError):
            dense_train_controlled(ARGS[0],ARGS[1],[0,0,0,0],*ARGS[3:])
        with self.assertRaises(ValueError):
            dense_train_controlled([1,16,16,16,2],*ARGS[1:],epochs=100)

    def test_catalogue_and_report(self):
        example = next(o['example'] for m in catalog()['modules']
                       for o in m['operations'] if o['name']=='dense_train_controlled')
        r = run_plan([example],budget=CREDITS['dense_train_controlled'])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')
        restore_model(r['report']['results'][0]['result']['model'])

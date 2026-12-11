import copy
import unittest
from omega_continual import dense_continual_update
from omega_knowledge import export_model, restore_model
from prometheus_deep import DenseNetwork
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report
from omega_operations import CREDITS


def fixture():
    model = DenseNetwork([1,2])
    model.parameters = [0.0]*4
    return (export_model(model), [[-2],[2]],[0,1], [[-1],[1]],[0,1],
            [[-1.5],[1.5]],[0,1], [[-2.5],[2.5]],[0,1])


class ContinualTests(unittest.TestCase):
    def test_acceptance_and_parent_ownership(self):
        args = fixture()
        original = copy.deepcopy(args)
        r = dense_continual_update(*args,epochs=20,rate=.05)
        self.assertTrue(r['accepted'])
        self.assertEqual(r['decision'],'recommend_candidate')
        self.assertEqual(r['selected_sha256'],r['candidate_sha256'])
        self.assertNotEqual(r['parent_sha256'],r['candidate_sha256'])
        self.assertGreater(r['adaptation_loss_gain'],0)
        self.assertFalse(r['registry_modified'])
        self.assertFalse(r['optimizer_resumed'])
        self.assertEqual(args,original)
        restore_model(r['model'])

    def test_rejection_restores_exact_parent(self):
        args = fixture()
        r = dense_continual_update(*args,epochs=3,min_adaptation_loss_gain=1)
        self.assertFalse(r['accepted'])
        self.assertEqual(r['decision'],'retain_parent')
        self.assertIn('insufficient_adaptation_gain',r['gate_failures'])
        self.assertEqual(r['model'],args[0])
        self.assertEqual(r['selected_sha256'],args[0]['sha256'])
        self.assertIsNot(r['model'],args[0])

    def test_reproducibility(self):
        args = fixture()
        self.assertEqual(dense_continual_update(*args,epochs=3,seed=7),
                         dense_continual_update(*args,epochs=3,seed=7))

    def test_retention_regression(self):
        args = list(fixture())
        args[2] = args[4] = [1,0]
        args[8] = [1,0]
        r = dense_continual_update(*args,epochs=20,rate=.05,
                                  max_retention_loss_increase=0)
        self.assertFalse(r['accepted'])
        self.assertIn('retention_loss_regression',r['gate_failures'])
        self.assertIn('retention_accuracy_regression',r['gate_failures'])

    def test_invalid_contracts(self):
        args = list(fixture())
        with self.assertRaises(ValueError):
            dense_continual_update(*args,seed=True)
        with self.assertRaises(ValueError):
            dense_continual_update(*args,max_retention_accuracy_drop=-1)
        bad = copy.deepcopy(args)
        bad[0]['parameters'][0] = 1
        with self.assertRaises(ValueError):
            dense_continual_update(*bad)
        bad = copy.deepcopy(args)
        bad[5] = bad[1]
        with self.assertRaises(ValueError):
            dense_continual_update(*bad)
        bad = copy.deepcopy(args)
        bad[6] = [0,0]
        with self.assertRaises(ValueError):
            dense_continual_update(*bad)

    def test_catalogue_and_report(self):
        example = next(o['example'] for m in catalog()['modules']
                       for o in m['operations'] if o['name']=='dense_continual_update')
        r = run_plan([example],budget=CREDITS['dense_continual_update'])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')
        restore_model(r['report']['results'][0]['result']['model'])

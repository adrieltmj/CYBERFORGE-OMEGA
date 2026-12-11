import base64
import copy
import unittest
from omega_model_compress import dense_compression_evaluate, restore_quantized_model
from omega_knowledge import export_model, restore_model, _digest
from prometheus_deep import DenseNetwork
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report
from omega_operations import CREDITS


def fixture():
    model = DenseNetwork([1,2])
    model.parameters = [-1.0,1.0,0.0,0.0]
    return export_model(model),[[-2],[2]],[0,1]


class CompressionTests(unittest.TestCase):
    def test_exact_and_payload(self):
        args = fixture()
        original = copy.deepcopy(args)
        r = dense_compression_evaluate(*args)
        self.assertTrue(r['accepted'])
        self.assertEqual(r['max_parameter_error'],0)
        self.assertEqual(r['max_probability_error'],0)
        self.assertEqual(r['raw_float64_bytes'],32)
        self.assertEqual(r['raw_quantized_bytes'],20)
        self.assertEqual(len(base64.b64decode(r['quantized_candidate']['codes_b64'])),4)
        self.assertEqual(restore_quantized_model(r['quantized_candidate']).parameters,
                         args[0]['parameters'])
        self.assertFalse(r['integer_inference'])
        self.assertEqual(args,original)

    def test_pruning_rejection(self):
        args = fixture()
        r = dense_compression_evaluate(*args,prune_fraction=.5,
                                      max_probability_error=0,max_loss_increase=0)
        self.assertFalse(r['accepted'])
        self.assertEqual(r['pruned_nonzero_weights'],1)
        self.assertIn('probability_error',r['gate_failures'])
        self.assertEqual(r['model'],args[0])

    def test_zero_and_subnormal(self):
        model = DenseNetwork([1,2])
        model.parameters = [5e-324,0.,0.,0.]
        r = dense_compression_evaluate(export_model(model),[[-1],[1]],[0,1])
        self.assertTrue(r['accepted'])
        self.assertEqual(restore_quantized_model(r['quantized_candidate']).parameters,
                         model.parameters)

    def test_corruption(self):
        r = dense_compression_evaluate(*fixture())
        state = copy.deepcopy(r['quantized_candidate'])
        state['scales'][0] *= 2
        with self.assertRaises(ValueError):
            restore_quantized_model(state)
        state = copy.deepcopy(r['quantized_candidate'])
        state['codes_b64'] = base64.b64encode(bytes([128,0,0,0])).decode()
        state['sha256'] = _digest({k:v for k,v in state.items() if k!='sha256'})
        with self.assertRaises(ValueError):
            restore_quantized_model(state)

    def test_invalid(self):
        for kwargs in ({'prune_fraction':True},{'prune_fraction':1},
                       {'max_probability_error':float('nan')},{'max_loss_increase':-1}):
            with self.assertRaises(ValueError):
                dense_compression_evaluate(*fixture(),**kwargs)
        model,rows,_ = fixture()
        with self.assertRaises(ValueError):
            dense_compression_evaluate(model,rows,[0,0])

    def test_catalogue_and_report(self):
        example = next(o['example'] for m in catalog()['modules']
                       for o in m['operations'] if o['name']=='dense_compression_evaluate')
        r = run_plan([example],budget=CREDITS['dense_compression_evaluate'])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')
        result = r['report']['results'][0]['result']
        restore_model(result['model'])
        restore_quantized_model(result['quantized_candidate'])

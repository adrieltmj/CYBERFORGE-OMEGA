import unittest
from unittest.mock import patch
from omega_inference import dense_inference
from omega_model_compress import dense_compression_evaluate
from omega_knowledge import export_model
from prometheus_deep import DenseNetwork
from omega_hpc_tensor import _torch, _cuda_available
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report


def fixture():
    model = DenseNetwork([2,3,2],seed=7)
    return export_model(model), [[-2,0],[0,1],[2,0]]


class InferenceTests(unittest.TestCase):
    def test_batches_and_reference(self):
        model,rows = fixture()
        a = dense_inference(model,rows,batch_size=1)
        b = dense_inference(model,rows,batch_size=3)
        self.assertEqual(a['probabilities'],b['probabilities'])
        self.assertEqual(a['batch_count'],3)
        self.assertLessEqual(a['max_reference_error'],1e-9)
        self.assertIsNone(a['median_inference_ms'])
        self.assertFalse(a['timing_measured'])

    def test_quantized_and_timing(self):
        model,rows = fixture()
        q = dense_compression_evaluate(model,rows,[0,1,1])['quantized_candidate']
        r = dense_inference(q,rows,measure=True,repeats=2)
        self.assertEqual(r['model_format'],'dense_symmetric_int8')
        self.assertFalse(r['integer_inference'])
        self.assertGreaterEqual(r['median_inference_ms'],0)

    def test_validation_no_fallback(self):
        model,rows = fixture()
        with patch('omega_inference._torch',return_value=None):
            with self.assertRaisesRegex(ValueError,'unavailable'):
                dense_inference(model,rows,backend='cuda')
        with patch('omega_inference._torch',side_effect=AssertionError('import')):
            with self.assertRaisesRegex(ValueError,'payload budget'):
                dense_inference(model,rows,backend='cuda',payload_limit=1)
        for kwargs in ({'backend':'auto'},{'batch_size':0},{'repeats':6},{'measure':1}):
            with self.assertRaises(ValueError):
                dense_inference(model,rows,**kwargs)
        with self.assertRaises(ValueError):
            dense_inference(model,[[float('nan'),0]])

    def test_torch_optional(self):
        if _torch() is None:
            self.skipTest('PyTorch unavailable')
        model,rows = fixture()
        r = dense_inference(model,rows,backend='torch-cpu')
        self.assertEqual(r['device'],'cpu')
        self.assertLessEqual(r['max_reference_error'],1e-9)

    def test_cuda_optional(self):
        if not _cuda_available(_torch()):
            self.skipTest('CUDA unavailable')
        model,rows = fixture()
        r = dense_inference(model,rows,backend='cuda')
        self.assertTrue(r['device'].startswith('cuda:'))

    def test_catalogue(self):
        example = next(o['example'] for m in catalog()['modules']
                       for o in m['operations'] if o['name']=='dense_inference')
        r = run_plan([example],budget=CREDITS['dense_inference'])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')

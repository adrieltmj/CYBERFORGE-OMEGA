import unittest
from unittest.mock import patch
from omega_training_backend import dense_train_backend
from omega_hpc_tensor import _torch, _cuda_available
from omega_knowledge import restore_model
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report

ARGS = ([1,3,2], [[-2],[-1],[1],[2]],[0,0,1,1],
        [[-1.5],[1.5]],[0,1], [[-2.5],[2.5]],[0,1])


class TrainingBackendTests(unittest.TestCase):
    def test_python_and_export(self):
        with patch('omega_training_backend._torch',side_effect=AssertionError('optional import')):
            r = dense_train_backend(*ARGS,epochs=3)
        self.assertEqual(r['backend'],'python_cpu')
        self.assertEqual(r['device'],'cpu')
        self.assertFalse(r['peak_memory_certified'])
        restore_model(r['model'])

    def test_no_silent_fallback(self):
        with patch('omega_training_backend._torch',return_value=None):
            for backend in ('torch-cpu','cuda'):
                with self.assertRaisesRegex(ValueError,'unavailable'):
                    dense_train_backend(*ARGS,backend=backend)
        with patch('omega_training_backend._torch',return_value=object()), \
                patch('omega_training_backend._cuda_available',return_value=False):
            with self.assertRaisesRegex(ValueError,'unavailable'):
                dense_train_backend(*ARGS,backend='cuda')

    def test_payload_before_import(self):
        with patch('omega_training_backend._torch',side_effect=AssertionError('optional import')):
            with self.assertRaisesRegex(ValueError,'payload budget'):
                dense_train_backend(*ARGS,backend='cuda',payload_limit=1)

    def test_torch_cpu_optional(self):
        if _torch() is None:
            self.skipTest('PyTorch unavailable')
        r = dense_train_backend(*ARGS,backend='torch-cpu',epochs=3)
        self.assertEqual(r['device'],'cpu')
        self.assertEqual(r['dtype'],'float64')
        self.assertEqual(r['evaluation_backend'],'python_cpu')
        restore_model(r['model'])
        self.assertAlmostEqual(r['validation']['cross_entropy'],
                               r['validation_history'][r['best_epoch']]['validation_cross_entropy'],places=10)

    def test_cuda_optional(self):
        torch = _torch()
        if not _cuda_available(torch):
            self.skipTest('CUDA unavailable')
        r = dense_train_backend(*ARGS,backend='cuda',epochs=3)
        self.assertTrue(r['device'].startswith('cuda:'))
        self.assertIsNotNone(r['device_snapshot'])
        restore_model(r['model'])

    def test_catalogue_and_report(self):
        example = next(o['example'] for m in catalog()['modules']
                       for o in m['operations'] if o['name']=='dense_train_backend')
        r = run_plan([example],budget=CREDITS['dense_train_backend'])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')

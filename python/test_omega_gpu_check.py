import unittest
from types import SimpleNamespace
from unittest.mock import patch
from omega_gpu_check import check_gpu
from omega_hpc_tensor import tensor_capabilities


class GPUCheckTests(unittest.TestCase):
    def test_budget_before_import(self):
        with patch('omega_gpu_check._torch') as load:
            self.assertEqual(check_gpu(64,payload_limit=1024)['status'],'rejected')
            load.assert_not_called()

    def test_missing(self):
        with patch('omega_gpu_check._torch',return_value=None):
            self.assertEqual(check_gpu()['status'],'unavailable')

    def test_cuda_memory_rejection(self):
        fake = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda:True,mem_get_info=lambda:(1,100)))
        with patch('omega_gpu_check._torch',return_value=fake), patch('omega_gpu_check.hpc_matmul') as compute:
            self.assertEqual(check_gpu(2,'cuda')['reason'],'device_free_memory')
            compute.assert_not_called()

    def test_failure_and_no_fallback(self):
        with patch('omega_gpu_check._torch',return_value=object()), patch('omega_gpu_check.hpc_matmul',return_value={'backend':'python','values':[[0,0],[0,0]]}):
            self.assertEqual(check_gpu(2)['status'],'failed')
        with patch('omega_gpu_check._torch',return_value=object()), patch('omega_gpu_check.hpc_matmul',side_effect=RuntimeError):
            self.assertEqual(check_gpu(2)['status'],'failed')

    def test_invalid(self):
        for args in ((True,), (65,), (2,'auto'), (2,'torch-cpu',True), (2,'cuda',98305)):
            with self.assertRaises(ValueError): check_gpu(*args)

    @unittest.skipUnless(tensor_capabilities()['torch-cpu'],'torch unavailable')
    def test_real_cpu(self):
        self.assertEqual(check_gpu(64)['status'],'verified')

    @unittest.skipUnless(tensor_capabilities()['cuda'],'CUDA unavailable')
    def test_real_cuda(self):
        self.assertEqual(check_gpu(64,'cuda')['status'],'verified')

    def test_malformed_results(self):
        for values in ([[0]], [[0,0],[0,float('nan')]], [[True,0],[0,0]]):
            with patch('omega_gpu_check._torch',return_value=object()), patch('omega_gpu_check.hpc_matmul',return_value={'backend':'torch-cpu','dtype':'float64','values':values}):
                self.assertEqual(check_gpu(2)['status'],'failed')

    def test_repeated_error_including_warmup(self):
        from omega_hpc import hpc_matmul
        calls = []
        def calculate(a,b,backend):
            result = hpc_matmul(a,b,'python')
            result['backend'] = backend
            calls.append(1)
            if len(calls)==1:
                result['values'][0][0] += 1
            return result
        with patch('omega_gpu_check._torch',return_value=object()), patch('omega_gpu_check.hpc_matmul',side_effect=calculate):
            result = check_gpu(2,repeats=2)
        self.assertEqual(len(calls),3)
        self.assertEqual(result['status'],'failed')
        self.assertGreater(result['max_abs_error'],0.9)
        self.assertGreaterEqual(result['median_ms'],0)

    def test_invalid_repeats_and_dtype(self):
        for repeats in (0,6,True,1.5):
            with self.assertRaises(ValueError): check_gpu(repeats=repeats)
        with patch('omega_gpu_check._torch',return_value=object()), patch('omega_gpu_check.hpc_matmul',return_value={'backend':'torch-cpu','dtype':'float32','values':[[0,0],[0,0]]}):
            self.assertEqual(check_gpu(2)['status'],'failed')

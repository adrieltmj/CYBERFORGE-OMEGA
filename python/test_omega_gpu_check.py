import unittest
from types import SimpleNamespace
from unittest.mock import patch
from omega_gpu_check import check_gpu, _cuda_snapshot
from omega_hpc_tensor import tensor_capabilities


def fake_cuda(free=1024, total=4096):
    return SimpleNamespace(cuda=SimpleNamespace(
        is_available=lambda: True, current_device=lambda: 1,
        get_device_properties=lambda index: SimpleNamespace(name='test GPU', major=8, minor=0),
        mem_get_info=lambda index: (free, total)))


class GPUCheckTests(unittest.TestCase):
    def test_budget_before_import(self):
        with patch('omega_gpu_check._torch') as load:
            self.assertEqual(check_gpu(64,payload_limit=1024)['status'],'rejected')
            load.assert_not_called()

    def test_missing(self):
        with patch('omega_gpu_check._torch',return_value=None):
            self.assertEqual(check_gpu()['status'],'unavailable')

    def test_cuda_memory_rejection(self):
        fake = fake_cuda(1, 100)
        with patch('omega_gpu_check._torch',return_value=fake), patch('omega_gpu_check.hpc_matmul') as compute:
            result = check_gpu(2,'cuda')
            self.assertEqual(result['reason'],'device_free_memory')
            self.assertEqual(result['device_index'], 1)
            self.assertEqual(result['total_device_bytes'], 100)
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
        result = check_gpu(64,'cuda')
        self.assertEqual(result['status'],'verified')
        self.assertIsInstance(result['device_index'], int)
        self.assertTrue(result['device_name'])
        self.assertGreaterEqual(result['total_device_bytes'], result['free_device_bytes'])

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

    def test_cuda_snapshot_metadata(self):
        fake = fake_cuda()
        with patch.object(fake.cuda, 'mem_get_info', wraps=fake.cuda.mem_get_info) as memory:
            self.assertEqual(_cuda_snapshot(fake), {'device_index':1, 'device_name':'test GPU',
                'compute_capability':[8,0], 'free_device_bytes':1024, 'total_device_bytes':4096})
            memory.assert_called_once_with(1)

    def test_invalid_cuda_memory_snapshot(self):
        for free, total in ((-1, 100), (101, 100), (0, 0), (True, 100)):
            with patch('omega_gpu_check._torch', return_value=fake_cuda(free,total)), patch('omega_gpu_check.hpc_matmul') as compute:
                self.assertEqual(check_gpu(2,'cuda')['status'],'failed')
                compute.assert_not_called()

    def test_cuda_device_change_rejected(self):
        fake = fake_cuda()
        with patch.object(fake.cuda, 'current_device', side_effect=[1, 2]), patch('omega_gpu_check._torch', return_value=fake), patch('omega_gpu_check.hpc_matmul') as compute:
            self.assertEqual(check_gpu(2,'cuda')['status'],'failed')
            compute.assert_not_called()

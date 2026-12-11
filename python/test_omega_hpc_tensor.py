import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from contextlib import nullcontext
from omega_hpc import hpc_matmul
from omega_hpc_tensor import tensor_capabilities, tensor_matmul, _check_tensor


class TensorHPCTests(unittest.TestCase):
    def test_missing(self):
        with patch('omega_hpc_tensor._torch', return_value=None):
            self.assertEqual(tensor_capabilities(), {'torch-cpu':False,'cuda':False})
            for backend in ('torch-cpu','cuda'):
                with self.assertRaises(ValueError):
                    hpc_matmul([[1]],[[2]],backend)

    def test_cuda_unavailable(self):
        fake = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda:False))
        with patch('omega_hpc_tensor._torch',return_value=fake):
            self.assertFalse(tensor_capabilities()['cuda'])
            with self.assertRaises(ValueError): hpc_matmul([[1]],[[2]],'cuda')

    def test_explicit_route(self):
        with patch('omega_hpc.tensor_matmul',return_value=[[6.0]]) as call:
            self.assertEqual(hpc_matmul([[2]],[[3]],'cuda')['backend'],'cuda')
            call.assert_called_once_with([[2.0]],[[3.0]],'cuda')

    def test_default_and_auto_cpu(self):
        with patch('omega_hpc.tensor_matmul') as call:
            self.assertEqual(hpc_matmul([[2]],[[3]])['values'],[[6]])
            self.assertEqual(hpc_matmul([[2]],[[3]],'auto')['backend'],'python')
            call.assert_not_called()

    def test_invalid_before_dispatch(self):
        with patch('omega_hpc.tensor_matmul') as call:
            with self.assertRaises(ValueError): hpc_matmul([[True]],[[1]],'cuda')
            call.assert_not_called()

    @unittest.skipUnless(tensor_capabilities()['torch-cpu'],'optional torch unavailable')
    def test_real_torch_cpu(self):
        a,b=[[1,2,3],[4,5,6]],[[7,8],[9,10],[11,12]]
        self.assertEqual(hpc_matmul(a,b,'torch-cpu')['values'],hpc_matmul(a,b)['values'])

    @unittest.skipUnless(tensor_capabilities()['cuda'],'CUDA unavailable')
    def test_real_cuda(self):
        a,b=[[1,2,3],[4,5,6]],[[7,8],[9,10],[11,12]]
        self.assertEqual(hpc_matmul(a,b,'cuda')['values'],hpc_matmul(a,b)['values'])

    def test_actual_tensor_metadata_validation(self):
        expected = dict(device='cuda:1', dtype='float64', shape=(2,3))
        _check_tensor(SimpleNamespace(**expected), 'cuda:1', 'float64', (2,3))
        for key, wrong in (('device','cuda:0'), ('dtype','float32'), ('shape',(3,2))):
            actual = dict(expected)
            actual[key] = wrong
            with self.assertRaises(ValueError):
                _check_tensor(SimpleNamespace(**actual), 'cuda:1', 'float64', (2,3))

    def test_cuda_output_checked_before_host_transfer(self):
        left = MagicMock(device='cuda:1', dtype='float64', shape=(1,1))
        right = MagicMock(device='cuda:1', dtype='float64', shape=(1,1))
        output = MagicMock(device='cpu', dtype='float64', shape=(1,1))
        left.__matmul__.return_value = output
        fake = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda:True, current_device=lambda:1),
            device=lambda kind, index: f'{kind}:{index}', float64='float64',
            no_grad=nullcontext, tensor=MagicMock(side_effect=[left,right]))
        with patch('omega_hpc_tensor._torch', return_value=fake):
            with self.assertRaises(ValueError):
                tensor_matmul([[2.0]], [[3.0]], 'cuda')
        output.cpu.assert_not_called()

    def test_cuda_explicit_device_and_valid_output(self):
        left = MagicMock(device='cuda:1', dtype='float64', shape=(1,1))
        right = MagicMock(device='cuda:1', dtype='float64', shape=(1,1))
        output = MagicMock(device='cuda:1', dtype='float64', shape=(1,1))
        output.cpu.return_value.tolist.return_value = [[6.0]]
        left.__matmul__.return_value = output
        fake = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda:True, current_device=lambda:1),
            device=lambda kind, index: f'{kind}:{index}', float64='float64',
            no_grad=nullcontext, tensor=MagicMock(side_effect=[left,right]))
        with patch('omega_hpc_tensor._torch', return_value=fake):
            self.assertEqual(tensor_matmul([[2.0]], [[3.0]], 'cuda'), [[6.0]])
        self.assertTrue(all(call.kwargs['device']=='cuda:1' for call in fake.tensor.call_args_list))
        output.cpu.assert_called_once()

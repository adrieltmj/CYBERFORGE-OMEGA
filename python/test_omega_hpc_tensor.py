import unittest
from types import SimpleNamespace
from unittest.mock import patch
from omega_hpc import hpc_matmul
from omega_hpc_tensor import tensor_capabilities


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

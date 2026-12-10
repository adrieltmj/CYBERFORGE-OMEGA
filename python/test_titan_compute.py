import unittest
from unittest.mock import patch
import titan_compute as titan


class TitanTests(unittest.TestCase):
    def test_cpu(self):
        result = titan.matmul([[1,2,3],[4,5,6]], [[7,8],[9,10],[11,12]], 'cpu')
        self.assertEqual(result['values'], [[58,64],[139,154]])
        self.assertEqual(result['backend'], 'cpu')

    def test_cpu_no_import(self):
        with patch('titan_compute._torch', side_effect=AssertionError):
            self.assertEqual(titan.matmul([[2]], [[3]], 'cpu')['values'], [[6]])

    def test_auto_fallback(self):
        with patch('titan_compute._torch', return_value=None):
            self.assertEqual(titan.matmul([[2]], [[3]])['backend'], 'cpu')

    def test_cuda_unavailable(self):
        with patch('titan_compute._torch', return_value=None):
            with self.assertRaises(RuntimeError):
                titan.matmul([[2]], [[3]], 'cuda')

    def test_invalid(self):
        for a,b in [([],[[1]]), ([[1],[2,3]],[[1]]), ([[1,2]],[[1]]),
                    ([[float('nan')]],[[1]]), ([[True]],[[1]]), ([[10**400]],[[1]]),
                    ([[1]*129],[[1]])]:
            with self.subTest(a=a), self.assertRaises(ValueError):
                titan.matmul(a,b,'cpu')

    def test_unknown_backend(self):
        with self.assertRaises(ValueError):
            titan.matmul([[1]],[[1]],'unknown')

    def test_capabilities_without_torch(self):
        with patch('titan_compute._torch', return_value=None):
            self.assertEqual(titan.capabilities(), {'cpu':True,'torch_cpu':False,'cuda':False,'max_dimension':128})

    def test_tensor_cpu(self):
        if not titan.capabilities()['torch_cpu']:
            self.skipTest('PyTorch not installed')
        result = titan.matmul([[1,2],[3,4]],[[5,6],[7,8]],'torch-cpu')
        self.assertEqual(result['values'], [[19,22],[43,50]])
        self.assertEqual(result['backend'], 'torch-cpu')

    def test_cuda(self):
        if not titan.capabilities()['cuda']:
            self.skipTest('CUDA unavailable')
        result = titan.matmul([[1,2],[3,4]],[[5,6],[7,8]],'cuda')
        self.assertEqual(result['values'], [[19,22],[43,50]])
        self.assertEqual(result['backend'], 'cuda')


if __name__ == '__main__':
    unittest.main()

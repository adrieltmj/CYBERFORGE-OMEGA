import copy
import unittest
from unittest.mock import patch
from omega_parallel import parallel_svd


class ParallelTests(unittest.TestCase):
    def test_serial_order(self):
        d = parallel_svd([[[3]], [[1]], [[2]]])
        self.assertEqual(d['backend'], 'serial')
        self.assertEqual([r['result']['singular_values'][0] for r in d['results']], [3,1,2])

    def test_process_equivalence(self):
        a = [[[3,1],[1,3]], [[1,2,3]], [[0]]]
        with patch('omega_parallel.os.process_cpu_count', return_value=2, create=True):
            p = parallel_svd(a, workers=2)
        self.assertEqual(p['backend'], 'process')
        self.assertEqual(p['results'], parallel_svd(a)['results'])
        self.assertEqual(p['worker_limit'], 2)

    def test_isolated_numerical_error(self):
        a = [[[1,2],[3]], [[2]]]
        self.assertEqual([r['status'] for r in parallel_svd(a)['results']], ['error','ok'])

    def test_bounds(self):
        for a,w in [([],1),([[[1]]]*5,1),([[[1]]],True),([[[1]]],5),([[[float('nan')]]],1),([[[1]*17]],1)]:
            with self.subTest(a=a,w=w), self.assertRaises(ValueError):
                parallel_svd(a,w)

    def test_immutable(self):
        a = [[[3,1],[1,3]], [[1,2]]]
        before = copy.deepcopy(a)
        parallel_svd(a)
        self.assertEqual(a,before)

    def test_single_job(self):
        self.assertEqual(parallel_svd([[[2]]], workers=4)['backend'], 'serial')

    def test_unavailable_backend(self):
        with patch('omega_parallel.os.process_cpu_count', return_value=2, create=True), patch('omega_parallel.ProcessPoolExecutor', side_effect=OSError):
            with self.assertRaises(ValueError):
                parallel_svd([[[1]],[[2]]], workers=2)

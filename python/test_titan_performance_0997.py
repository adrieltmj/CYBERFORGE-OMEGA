import math
import random
import unittest
from unittest.mock import patch
from omega_matrix import matrix_product
from omega_science_plus import batch_statistics


class TitanPerformanceTests(unittest.TestCase):
    def test_reference(self):
        rng = random.Random(107)
        for _ in range(250):
            m,k,n = (rng.randrange(1,9) for _ in range(3))
            a = [[rng.uniform(-1e6,1e6) for _ in range(k)] for _ in range(m)]
            b = [[rng.uniform(-1e6,1e6) for _ in range(n)] for _ in range(k)]
            expected = [[math.fsum(x*y for x,y in zip(row,col))
                         for col in zip(*b)] for row in a]
            self.assertEqual(matrix_product(a,b)['values'], expected)

    def test_cancellation(self):
        self.assertEqual(matrix_product([[1e6,1e-10,-1e6]],[[1],[1],[1]])['values'],[[1e-10]])

    def test_no_pool(self):
        with patch('omega_science_plus.ThreadPoolExecutor', side_effect=AssertionError):
            self.assertEqual(batch_statistics([[1,3]],4),
                             {'results':[{'mean':2.,'variance':1.}],'workers':4})
            self.assertEqual(len(batch_statistics([[1],[2]],1)['results']),2)

    def test_parallel_order(self):
        rows = [[3.,7.],[-2.,0.,2.],[4.]]
        expected = batch_statistics(rows,1)['results']
        for workers in (2,3,4):
            self.assertEqual(batch_statistics(rows,workers)['results'],expected)

    def test_limits(self):
        with self.assertRaises(ValueError):
            batch_statistics([[1]],True)
        with self.assertRaises(ValueError):
            batch_statistics([[float('nan')]],1)
        with self.assertRaises(ValueError):
            matrix_product([[0]*16]*16,[[0]]*16)

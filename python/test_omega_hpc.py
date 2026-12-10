import copy
import unittest
from unittest.mock import patch
from omega_hpc import hpc_matmul, compare_cpu, _numpy


class HPCTests(unittest.TestCase):
    def test_rectangular(self):
        self.assertEqual(hpc_matmul([[1,2,3]],[[1,2],[3,4],[5,6]])['values'],[[22,28]])

    def test_immutable(self):
        a,b = [[1,2]],[[3],[4]]
        original = copy.deepcopy((a,b))
        hpc_matmul(a,b)
        self.assertEqual((a,b),original)

    def test_bounds(self):
        for a,b in [([],[[1]]),([[True]],[[1]]),([[float('nan')]],[[1]]),([[1,2]],[[1]]),([[1],[1,2]],[[1]]),([[1]*65],[[1]])]:
            with self.assertRaises(ValueError): hpc_matmul(a,b)
        with self.assertRaises(ValueError): hpc_matmul([[1]],[[1]],'unknown')

    def test_optional_missing(self):
        with patch('omega_hpc._numpy',return_value=None):
            with self.assertRaises(ValueError): hpc_matmul([[1]],[[1]],'numpy')
            self.assertEqual(compare_cpu(2,1)['cases'][1]['status'],'unavailable')

    @unittest.skipIf(_numpy() is None,'optional NumPy unavailable')
    def test_numpy(self):
        a,b = [[1,2],[3,4]],[[5],[6]]
        self.assertEqual(hpc_matmul(a,b,'numpy')['values'],hpc_matmul(a,b)['values'])

    def test_benchmark(self):
        report = compare_cpu(8,2)
        self.assertTrue(report['passed'])
        self.assertEqual(report['cases'][0]['backend'],'python')
        self.assertGreaterEqual(report['cases'][0]['median_ms'],0)

    def test_benchmark_bounds(self):
        for n,r in [(1,1),(65,1),(True,1),(2,0),(2,10)]:
            with self.assertRaises(ValueError): compare_cpu(n,r)

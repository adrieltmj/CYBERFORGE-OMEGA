import unittest
from unittest.mock import patch
from omega_hpc_benchmark import benchmark, _error


class BenchmarkTests(unittest.TestCase):
    def test_real_python_and_blocked(self):
        r=benchmark(8,2,['python','python-blocked'],True)
        self.assertTrue(r['all_requested_verified'])
        self.assertEqual(r['cases'][0]['speedup_vs_python'],1)
        self.assertGreater(r['cases'][1]['packed_workspace_bytes'],0)
        self.assertGreater(r['cases'][0]['python_traced_peak_bytes'],0)

    def test_unavailable(self):
        with patch('omega_hpc_benchmark._resolve',return_value=None):
            r=benchmark(2,1,['cuda'])
        self.assertFalse(r['passed'])
        self.assertFalse(r['all_requested_verified'])
        self.assertEqual(r['cases'][0]['status'],'unavailable')

    def test_wrong_result(self):
        with patch('omega_hpc_benchmark._resolve',return_value=lambda a,b:{'values':[[0]]}):
            r=benchmark(2,1,['python'])
        self.assertEqual(r['cases'][0]['status'],'failed')
        self.assertFalse(r['passed'])

    def test_optional_absence_does_not_fail_python(self):
        from omega_hpc_benchmark import _resolve
        with patch('omega_hpc_benchmark._resolve',side_effect=lambda n: None if n=='cuda' else _resolve(n)):
            r=benchmark(2,1,['python','cuda'])
        self.assertTrue(r['passed'])
        self.assertFalse(r['all_requested_verified'])

    def test_invalid_options(self):
        for size,repeats,names in ((True,1,['python']),(65,1,['python']),(2,10,['python']),(2,1,[]),(2,1,['python','python']),(2,1,['bad']),(2,1,[[]])):
            with self.assertRaises(ValueError): benchmark(size,repeats,names)

    def test_invalid_values(self):
        for value in ([[True]],[[float('nan')]],[[2]],[[1,1]]):
            with self.assertRaises(ValueError): _error({'values':value},[[1]])

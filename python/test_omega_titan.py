import unittest
from unittest.mock import patch
from omega_titan import capabilities, compare_backends
from omega_matrix import matrix_product


class TitanTests(unittest.TestCase):
    def test_capabilities(self):
        r=capabilities()
        self.assertEqual(r['gpu_status'],'not_tested')
        self.assertIsInstance(r['rust_executable_present'],bool)
        self.assertTrue(r['python'])

    def test_missing_native(self):
        with patch('omega_titan.capabilities',return_value={'rust_executable_present':False}):
            a,b=compare_backends(2)['results']
        self.assertEqual(a['status'],'verified')
        self.assertLessEqual(a['min_ms'],a['median_ms'])
        self.assertEqual(b,{'backend':'rust','status':'unavailable'})

    def test_mock_native(self):
        def fake(a,b,backend):
            return dict(matrix_product(a,b),backend=backend)
        with patch('omega_titan.capabilities',return_value={'rust_executable_present':True}),patch('omega_titan.matrix_product',side_effect=fake):
            self.assertEqual([x['status'] for x in compare_backends(1)['results']],['verified','verified'])

    def test_native_failure(self):
        def fake(a,b,backend):
            if backend=='rust': raise ValueError('failed')
            return matrix_product(a,b)
        with patch('omega_titan.capabilities',return_value={'rust_executable_present':True}),patch('omega_titan.matrix_product',side_effect=fake):
            self.assertEqual(compare_backends(1)['results'][1],{'backend':'rust','status':'failed'})

    def test_budget(self):
        for n in (0,4,True,1.5):
            with self.assertRaises(ValueError): compare_backends(n)

import unittest
from types import SimpleNamespace
from unittest.mock import patch
from omega_hpc_native import native_matmul, native_module


class NativeHPCTests(unittest.TestCase):
    def test_missing(self):
        with patch('omega_hpc_native.native_module', return_value=None):
            with self.assertRaises(ValueError): native_matmul([[1]], [[2]])

    def test_dispatch(self):
        with patch('omega_hpc_native.native_module', return_value=SimpleNamespace(matmul=lambda a,b:[[22,28]])):
            self.assertEqual(native_matmul([[1,2,3]], [[1,2],[3,4],[5,6]]), [[22,28]])

    def test_bad_output(self):
        for result in (None, [[1,2]], [[True]], [[float('nan')]], [[float('inf')]], ['bad']):
            with self.subTest(result=result), patch('omega_hpc_native.native_module', return_value=SimpleNamespace(matmul=lambda a,b:result)):
                with self.assertRaises(ValueError): native_matmul([[1]], [[2]])

    def test_backend_failure(self):
        def fail(a,b): raise RuntimeError('failure')
        with patch('omega_hpc_native.native_module', return_value=SimpleNamespace(matmul=fail)):
            with self.assertRaises(ValueError): native_matmul([[1]], [[2]])

    def test_module_without_matmul(self):
        with patch.dict('sys.modules', {'omega_native': SimpleNamespace()}):
            self.assertIsNone(native_module())

    @unittest.skipIf(native_module() is None, 'optional Rust extension unavailable')
    def test_real_extension(self):
        self.assertEqual(native_matmul([[1,2,3]], [[1,2],[3,4],[5,6]]), [[22,28]])

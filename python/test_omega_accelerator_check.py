import unittest
from types import SimpleNamespace
from unittest.mock import patch
from omega_accelerator_check import verify, _check


class AcceleratorCheckTests(unittest.TestCase):
    def test_missing(self):
        with patch('omega_accelerator_check._optional', return_value=None):
            report = verify()
        self.assertEqual([r['status'] for r in report['results']], ['unavailable']*4)
        self.assertFalse(report['simd_instruction_verified'])

    def test_native(self):
        def matmul(a, b):
            return [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
        native = SimpleNamespace(matmul=matmul, matmul_lanes=matmul)
        with patch('omega_accelerator_check._optional', side_effect=lambda n: native if n == 'omega_native' else None):
            self.assertEqual([r['status'] for r in verify()['results']], ['verified','verified','unavailable','unavailable'])

    def test_invalid_results(self):
        for value in ([[float('nan')]], [[True]], [[0, 1]], None, [[9]]):
            self.assertEqual(_check('test', lambda a,b: value, [[1]], [[1]], [[1]])['status'], 'failed')

    def test_exception(self):
        def broken(a,b):
            raise RuntimeError('failure')
        self.assertEqual(_check('test', broken, [[1]], [[1]], [[1]])['status'], 'failed')

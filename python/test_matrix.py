import unittest
from omega_bridge import matmul
from omega_test_support import require_rust_cli

class TestMatrix(unittest.TestCase):
    def test_reference(self):
        require_rust_cli(self)
        self.assertEqual(matmul([[1,2,3],[4,5,6]], [[7,8],[9,10],[11,12]]),
                         [[58,64],[139,154]])
    def test_cancellation(self):
        require_rust_cli(self)
        self.assertEqual(matmul([[1e16,1,-1e16]], [[1],[1],[1]]), [[1]])
    def test_ragged(self):
        with self.assertRaises(ValueError):
            matmul([[1],[2,3]], [[1]])
    def test_mismatch(self):
        with self.assertRaises(ValueError):
            matmul([[1,2]], [[1]])
    def test_nonfinite(self):
        with self.assertRaises(ValueError):
            matmul([[float("inf")]], [[1]])
    def test_limit(self):
        with self.assertRaises(ValueError):
            matmul([[1]*16]*16, [[1]]*16)

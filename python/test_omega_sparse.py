import math
import random
import unittest
from omega_sparse import sparse_encode, sparse_matvec


def multiply(a, v):
    s = sparse_encode(a)
    return sparse_matvec(s['rows'], s['cols'], s['values'], s['indices'], s['indptr'], v)


class SparseTests(unittest.TestCase):
    def test_encoding(self):
        r = sparse_encode([[0, 3, 0], [2, 0, -1]])
        self.assertEqual((r['values'], r['indices'], r['indptr']), ([3, 2, -1], [1, 0, 2], [0, 1, 3]))
        self.assertEqual(r['nnz'], 3)
        self.assertEqual(r['csr_payload_bytes'], 48)
        self.assertEqual(r['dense_payload_bytes'], 48)

    def test_zero_rows(self):
        self.assertEqual(multiply([[0, 0], [1, 0], [0, 0]], [5, 6])['values'], [0, 5, 0])
        self.assertEqual(multiply([[0]], [1])['values'], [0])

    def test_cancellation(self):
        self.assertEqual(multiply([[1e6, 1e-10, -1e6]], [1, 1, 1])['values'], [1e-10])

    def test_random_reference(self):
        rng = random.Random(71)
        for _ in range(100):
            m, n = rng.randint(1, 20), rng.randint(1, 20)
            a = [[rng.uniform(-5, 5) if rng.random() < .2 else 0 for _ in range(n)] for _ in range(m)]
            v = [rng.uniform(-3, 3) for _ in range(n)]
            self.assertEqual(multiply(a, v)['values'], [math.fsum(x*y for x,y in zip(row,v)) for row in a])

    def test_large_diagonal(self):
        a = [[int(i == j) for j in range(128)] for i in range(128)]
        s = sparse_encode(a)
        self.assertEqual(s['nnz'], 128)
        self.assertEqual(s['csr_payload_bytes'], 2052)
        self.assertEqual(multiply(a, list(range(128)))['values'], list(range(128)))

    def test_invalid_dense(self):
        for a in ([], [[]], [[True]], [[float('nan')]], [[1], [1, 2]], [[1]*129], [[1]*128 for _ in range(17)]):
            with self.assertRaises(ValueError): sparse_encode(a)

    def test_invalid_csr(self):
        for args in ((1, 2, [1, 2], [0, 0], [0, 2], [1, 1]),
                     (1, 2, [1, 2], [1, 0], [0, 2], [1, 1]),
                     (1, 2, [0], [0], [0, 1], [1, 1]),
                     (1, 2, [1], [2], [0, 1], [1, 1]),
                     (1, 2, [1], [0], [1, 1], [1, 1]),
                     (2, 2, [1], [0], [0, 1, 0], [1, 1]),
                     (1, 2, [1], [True], [0, 1], [1, 1]),
                     (1, 2, [1], [0], [0, 1], [float('inf'), 1]),
                     (True, 2, [], [], [0, 0], [1, 1])):
            with self.assertRaises(ValueError): sparse_matvec(*args)

    def test_inputs_not_mutated(self):
        v, idx, ptr, x = [3], [1], [0, 1], [5, 6]
        self.assertEqual(sparse_matvec(1, 2, v, idx, ptr, x)['values'], [18])
        self.assertEqual((v, idx, ptr, x), ([3], [1], [0, 1], [5, 6]))

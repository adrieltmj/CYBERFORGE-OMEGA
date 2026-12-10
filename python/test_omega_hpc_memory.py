import copy
import math
import random
import unittest
from omega_hpc_memory import blocked_matmul


class MemoryTests(unittest.TestCase):
    def test_rectangular(self):
        self.assertEqual(blocked_matmul([[1,2,3],[4,5,6]],[[7,8],[9,10],[11,12]])['values'],[[58,64],[139,154]])

    def test_budget_and_tail(self):
        a,b = [[1,2]], [[1,2,3,4,5],[6,7,8,9,10]]
        r = blocked_matmul(a,b,32)
        self.assertEqual(r['block_columns'],2)
        self.assertEqual(r['packed_workspace_bytes'],32)
        self.assertEqual(r['values'],[[13,16,19,22,25]])

    def test_single_column_budget(self):
        self.assertEqual(blocked_matmul([[2]],[[3,4]],8)['values'],[[6,8]])
        with self.assertRaises(ValueError): blocked_matmul([[1,2]],[[1],[2]],8)

    def test_cancellation(self):
        self.assertEqual(blocked_matmul([[1e6,1e-10,-1e6]],[[1],[1],[1]],24)['values'],[[1e-10]])

    def test_immutable(self):
        a,b=[[1,2]],[[3],[4]]
        original=copy.deepcopy((a,b))
        blocked_matmul(a,b)
        self.assertEqual((a,b),original)

    def test_invalid(self):
        for a,b in (([],[[1]]),([[True]],[[1]]),([[float('nan')]],[[1]]),([[1,2]],[[1]]),([[1],[2,3]],[[1]]),([[1]*65],[[1]])):
            with self.assertRaises(ValueError): blocked_matmul(a,b)
        for budget in (True,7,32769,1.5):
            with self.assertRaises(ValueError): blocked_matmul([[1]],[[1]],budget)

    def test_seeded_reference(self):
        rng=random.Random(706)
        for _ in range(80):
            m,k,n=(rng.randint(1,16) for _ in range(3))
            a=[[rng.uniform(-10,10) for _ in range(k)] for _ in range(m)]
            b=[[rng.uniform(-10,10) for _ in range(n)] for _ in range(k)]
            expected=[[math.fsum(float(x)*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
            result=blocked_matmul(a,b,8*k*rng.randint(1,n))
            self.assertEqual(result['values'],expected)
            self.assertLessEqual(result['packed_workspace_bytes'],result['workspace_limit_bytes'])

    def test_max_shape(self):
        a=[[1]*64 for _ in range(64)]
        result=blocked_matmul(a,a,512)
        self.assertEqual(result['values'],[[64]*64 for _ in range(64)])
        self.assertEqual(result['packed_workspace_bytes'],512)

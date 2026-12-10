import math
import random
import unittest
from omega_tensor import tensor_contract, tensor_permute


class TensorTests(unittest.TestCase):
    def test_transpose(self):
        self.assertEqual(tensor_permute([2,3], [1,2,3,4,5,6], [1,0]), {'shape':[3,2], 'values':[1,4,2,5,3,6], 'layout':'row-major'})

    def test_rank_three_roundtrip(self):
        r = tensor_permute([2,3,4], list(range(24)), [2,0,1])
        self.assertEqual(tensor_permute(r['shape'], r['values'], [1,2,0])['values'], list(range(24)))

    def test_matrix_product(self):
        r = tensor_contract([2,3],[1,2,3,4,5,6],[3,2],[7,8,9,10,11,12],1,0)
        self.assertEqual((r['shape'],r['values']),([2,2],[58,64,139,154]))

    def test_scalar_and_cancellation(self):
        r = tensor_contract([3],[1e6,1e-10,-1e6],[3],[1,1,1],0,0)
        self.assertEqual((r['shape'],r['values']),([], [1e-10]))

    def test_nonterminal_axes(self):
        r = tensor_contract([2,3,2],list(range(12)),[2,2],[1,2,3,4],0,1)
        self.assertEqual(r['shape'], [3,2,2])
        self.assertEqual(r['values'], [sum((j*2+k+6*i)*[1,2,3,4][2*l+i] for i in range(2)) for j in range(3) for k in range(2) for l in range(2)])

    def test_seeded_reference(self):
        rng = random.Random(72)
        for _ in range(80):
            m,k,n = [rng.randint(1,8) for _ in range(3)]
            x = [rng.uniform(-3,3) for _ in range(m*k)]
            y = [rng.uniform(-3,3) for _ in range(k*n)]
            r = tensor_contract([m,k],x,[k,n],y,1,0)
            self.assertEqual(r['values'], [math.fsum(x[i*k+p]*y[p*n+j] for p in range(k)) for i in range(m) for j in range(n)])

    def test_invalid(self):
        for shape,values,axes in (([],[],[]),([True],[1],[0]),([2],[1],[0]),([1],[float('nan')],[0]),([1],[True],[0]),([2,2],[1]*4,[0,0]),([1],[1],[False]),([128,128],[],[0,1])):
            with self.assertRaises(ValueError): tensor_permute(shape,values,axes)
        for ax in (-1,True,2):
            with self.assertRaises(ValueError): tensor_contract([2],[1,2],[2],[1,2],ax,0)
        with self.assertRaises(ValueError): tensor_contract([2],[1,2],[1],[1],0,0)

    def test_output_budget(self):
        with self.assertRaises(ValueError): tensor_contract([128,1],[1]*128,[1,128],[1]*128,1,0)
        with self.assertRaises(ValueError): tensor_contract([1,1,1,1],[1],[1,1,1],[1],0,0)

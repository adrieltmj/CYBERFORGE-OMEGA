import math
import unittest
from unittest.mock import patch
from prometheus_tensor import TensorTape


class TensorTests(unittest.TestCase):
    def test_rank_four(self):
        t=TensorTape(); x=t.variable((2,2,2,2),list(range(16)))
        y=t.reshape(x,(4,4)); z=t.sum(y)
        self.assertEqual(t.value(z).values,(120.,))
        self.assertEqual(t.backward(z)[x].values,(1.,)*16)

    def test_shared_gradient(self):
        t=TensorTape(); x=t.variable((2,),[2,3]); y=t.sum(t.add(t.multiply(x,x),x))
        self.assertEqual(t.backward(y)[x].values,(5.,7.))

    def test_activation(self):
        t=TensorTape(); x=t.variable((3,),[-1,0,2]); y=t.sum(t.relu(x))
        self.assertEqual(t.backward(y)[x].values,(0.,0.,1.))
        z=t.sum(t.tanh(x)); self.assertAlmostEqual(t.backward(z)[x].values[0],1-math.tanh(1)**2)

    def test_matmul(self):
        t=TensorTape(); a=t.variable((2,3),[1,2,3,4,5,6]); b=t.variable((3,2),[7,8,9,10,11,12]); c=t.matmul(a,b)
        self.assertEqual(t.value(c).values,(58.,64.,139.,154.))
        g=t.backward(t.sum(c))
        self.assertEqual(g[a].values,(15.,19.,23.,15.,19.,23.))
        self.assertEqual(g[b].values,(5.,5.,7.,7.,9.,9.))

    def test_finite_difference(self):
        a=[.2,.5,-.3,.8]; b=[.4,.6,.1,-.2]
        def calc(a,b):
            t=TensorTape(); x=t.variable((2,2),a); y=t.variable((2,2),b); z=t.sum(t.tanh(t.matmul(x,y)))
            return t.value(z).values[0],t.backward(z)[x].values,t.backward(z)[y].values
        _,ga,gb=calc(a,b)
        for source,gradient,first in ((a,ga,True),(b,gb,False)):
            for i,g in enumerate(gradient):
                p,m=source[:],source[:]; p[i]+=1e-5; m[i]-=1e-5
                hi,lo=(calc(p,b)[0],calc(m,b)[0]) if first else (calc(a,p)[0],calc(a,m)[0])
                self.assertAlmostEqual(g,(hi-lo)/2e-5,places=8)

    def test_invalid_shape(self):
        t=TensorTape()
        for shape in ((),(0,),(True,),(65,),(64,64,2),(1,1,1,1,1)):
            with self.assertRaises(ValueError): t.variable(shape,[1])
        with self.assertRaises(ValueError): t.variable((2,),[1])

    def test_invalid_values(self):
        for x in (float('nan'),float('inf'),True,10**101):
            with self.assertRaises(ValueError): TensorTape().variable((1,),[x])

    def test_mismatch(self):
        t=TensorTape(); x=t.variable((2,),[1,2]); y=t.variable((1,2),[1,2])
        for f in (t.add,t.multiply,t.matmul):
            with self.assertRaises(ValueError): f(x,y)
        with self.assertRaises(ValueError): t.reshape(x,(3,))

    def test_limits(self):
        with patch('prometheus_tensor.MAX_TOTAL',3):
            t=TensorTape(); t.variable((2,),[1,2])
            with self.assertRaises(ValueError): t.variable((2,),[1,2])
        with patch('prometheus_tensor.MAX_NODES',1):
            t=TensorTape(); x=t.variable((1,),[1])
            with self.assertRaises(ValueError): t.sum(x)

    def test_scalar_and_disconnected(self):
        t=TensorTape(); x=t.variable((2,),[1,2]); y=t.variable((1,),[3]); z=t.sum(x)
        with self.assertRaises(ValueError): t.backward(x)
        self.assertEqual(t.backward(z)[y].values,(0.,))
        self.assertEqual(t.backward(z),t.backward(z))

    def test_invalid_index(self):
        t=TensorTape()
        with self.assertRaises(ValueError): t.value(-1)

    def test_overflow_budget(self):
        t=TensorTape(); a=t.variable((1,),[1e100])
        with self.assertRaises(ValueError): t.multiply(a,a)

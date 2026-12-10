import math
import unittest
from prometheus_tensor import TensorTape
from prometheus_deep import DenseNetwork

X=[[-2,0],[-1,0],[0,1],[0,2],[1,0],[2,0]]
Y=[0,0,1,1,2,2]

class DeepTests(unittest.TestCase):
    def test_cross_entropy(self):
        t=TensorTape(); a=t.variable((1,3),[1000,1000,1000]); b=t.variable((1,3),[0,1,0]); c=t.cross_entropy(a,b)
        self.assertAlmostEqual(t.value(c).values[0],math.log(3))
        for x,y in zip(t.backward(c)[a].values,[1/3,-2/3,1/3]): self.assertAlmostEqual(x,y)

    def test_invalid_target(self):
        t=TensorTape(); a=t.variable((1,2),[1,2]); b=t.variable((1,2),[1,1])
        with self.assertRaises(ValueError): t.cross_entropy(a,b)

    def test_gradient(self):
        m=DenseNetwork([2,3,3]); _,g=m._graph([.4,-.2],2)
        for i,x in enumerate(m.parameters[:]):
            m.parameters[i]=x+1e-5; a=m._graph([.4,-.2],2)[0]
            m.parameters[i]=x-1e-5; b=m._graph([.4,-.2],2)[0]
            m.parameters[i]=x
            self.assertAlmostEqual(g[i],(a-b)/2e-5,places=7)

    def test_training(self):
        m=DenseNetwork([2,4,4,3]); original=m.parameters[:]
        a=m.train(X,Y,epochs=100)
        self.assertEqual([max(range(3),key=lambda k:a.predict(r)[k]) for r in X],Y)
        self.assertEqual(m.parameters,original)
        self.assertLess(sum(a._graph(r,y)[0] for r,y in zip(X,Y)),.2)

    def test_probability(self):
        p=DenseNetwork([2,3]).predict([1,2]); self.assertAlmostEqual(sum(p),1)
        self.assertTrue(all(0<=v<=1 for v in p))

    def test_determinism(self):
        m=DenseNetwork([2,3,3]); self.assertEqual(m.train(X,Y,epochs=5).parameters,m.train(X,Y,epochs=5).parameters)

    def test_invalid(self):
        for widths in ([1],[2,1],[2,17,3],[True,3]):
            with self.assertRaises(ValueError): DenseNetwork(widths)
        m=DenseNetwork([2,3]);
        with self.assertRaises(ValueError): m.train(X,[0,0,1,1,2,3])
        with self.assertRaises(ValueError): m.predict([float('nan'),1])

    def test_budget(self):
        with self.assertRaises(ValueError): DenseNetwork([16,16,16,16,16]).train([[0]*16]*128,[0]*128,epochs=300)

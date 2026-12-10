import math
import unittest
from prometheus_trainable_attention import AttentionTape, AttentionLayer


class AttentionGradientTests(unittest.TestCase):
    def test_mask(self):
        t=AttentionTape(); x=t.variable((2,2),[0,0,0,0]); p=t.row_softmax(x,True)
        self.assertEqual(t.value(p).values,(1.,0.,.5,.5))
        w=t.variable((2,2),[1,9,1,2]); loss=t.sum(t.multiply(p,w))
        self.assertEqual(t.backward(loss)[x].values,(0.,0.,-.25,.25))

    def test_transpose(self):
        t=AttentionTape(); x=t.variable((2,3),[1,2,3,4,5,6]); y=t.transpose(x)
        self.assertEqual(t.value(y).values,(1.,4.,2.,5.,3.,6.))
        w=t.variable((3,2),[1,2,3,4,5,6]); g=t.backward(t.sum(t.multiply(y,w)))
        self.assertEqual(g[x].values,(1.,3.,5.,2.,4.,6.))

    def test_gradient(self):
        m=AttentionLayer(2); x=[[.3,.5],[.7,-.2]]; y=[[.2,.4],[.4,.6]]
        _,g=m.loss_gradient(x,y)
        for i,p in enumerate(m.parameters[:]):
            m.parameters[i]=p+1e-5; a=m.loss_gradient(x,y)[0]
            m.parameters[i]=p-1e-5; b=m.loss_gradient(x,y)[0]
            m.parameters[i]=p
            self.assertAlmostEqual(g[i],(a-b)/2e-5,places=7)

    def test_prefix(self):
        m=AttentionLayer(2); x=[[1,2],[2,1]]
        self.assertEqual(m.predict(x),m.predict(x+[[3,4]])[:2])

    def test_training(self):
        m=AttentionLayer(2); x=[[1,0],[0,1],[1,1]]; y=[[1,0],[.5,.5],[2/3,2/3]]
        old=m.parameters[:]; initial=m.loss_gradient(x,y)[0]; trained=m.train(x,y,epochs=100)
        self.assertLess(trained.loss_gradient(x,y)[0],initial*.1)
        self.assertEqual(m.parameters,old)

    def test_invalid(self):
        with self.assertRaises(ValueError): AttentionLayer(9)
        m=AttentionLayer(2)
        with self.assertRaises(ValueError): m.predict([[1]])
        with self.assertRaises(ValueError): m.predict([[math.nan,0]])
        with self.assertRaises(ValueError): m.train([[1,0]],[[1,0]],epochs=201)

    def test_shared_node(self):
        t=AttentionTape(); x=t.variable((1,2),[2,3]); loss=t.sum(t.multiply(x,x))
        self.assertEqual(t.backward(loss)[x].values,(4.,6.))

    def test_shape(self):
        t=AttentionTape(); x=t.variable((2,3),[0]*6)
        with self.assertRaises(ValueError): t.row_softmax(x,True)

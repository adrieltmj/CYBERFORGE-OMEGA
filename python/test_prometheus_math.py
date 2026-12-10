import math
import unittest
from unittest.mock import patch
from prometheus_math import Tape, Adam, binary_metrics


class MathTests(unittest.TestCase):
    def test_shared_gradient(self):
        t=Tape(); x=t.variable(3); y=t.multiply(x,x); z=t.add(y,x)
        self.assertEqual(t.value(z),12)
        self.assertEqual(t.backward(z)[x],7)

    def test_chain_rule(self):
        t=Tape(); x=t.variable(.3); y=t.tanh(t.multiply(x,x))
        self.assertAlmostEqual(t.backward(y)[x],.6*(1-math.tanh(.09)**2))

    def test_finite_difference(self):
        t=Tape(); x=t.variable(.7); y=t.tanh(t.multiply(x,x))
        h=1e-5
        expected=(math.tanh((.7+h)**2)-math.tanh((.7-h)**2))/(2*h)
        self.assertAlmostEqual(t.backward(y)[x],expected,places=8)

    def test_disconnected(self):
        t=Tape(); x=t.variable(1); y=t.variable(2)
        self.assertEqual(t.backward(x),[1,0])
        self.assertEqual(t.backward(y),[0,1])

    def test_graph_limit(self):
        with patch('prometheus_math.MAX_NODES',2):
            t=Tape(); t.variable(1); t.variable(2)
            with self.assertRaises(ValueError): t.variable(3)

    def test_invalid_node(self):
        with self.assertRaises(ValueError): Tape().backward(-1)

    def test_nonfinite(self):
        with self.assertRaises(ValueError): Tape().variable(float('nan'))

    def test_adam(self):
        opt=Adam(1,rate=.1); x=[0.]
        for _ in range(300):
            t=Tape(); a=t.variable(x[0]); b=t.add(a,t.variable(-3)); loss=t.multiply(b,b)
            x=opt.step(x,[t.backward(loss)[a]])
        self.assertAlmostEqual(x[0],3,places=5)

    def test_adam_failed_step(self):
        opt=Adam(1)
        with self.assertRaises(ValueError): opt.step([1],[float('inf')])
        self.assertEqual(opt.steps,0)
        self.assertEqual(opt.step([1],[2]),Adam(1).step([1],[2]))

    def test_adam_settings(self):
        for kwargs in ({'rate':0},{'beta1':1},{'epsilon':0}):
            with self.assertRaises(ValueError): Adam(1,**kwargs)

    def test_metrics(self):
        result=binary_metrics([0,0,1,1],[.1,.8,.2,.9])
        self.assertEqual([result[k] for k in ('tp','tn','fp','fn')],[1,1,1,1])
        self.assertEqual(result['f1'],.5)
        self.assertAlmostEqual(result['brier'],.325)

    def test_undefined_metrics(self):
        r=binary_metrics([0],[0])
        self.assertIsNone(r['precision'])
        self.assertIsNone(r['recall'])
        self.assertIsNone(r['f1'])

    def test_invalid_metrics(self):
        with self.assertRaises(ValueError): binary_metrics([0],[1.1])

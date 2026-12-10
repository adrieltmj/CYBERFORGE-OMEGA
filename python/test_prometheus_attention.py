import math
import unittest
from prometheus_attention import attention, positional, layer_norm, gelu, TransformerBlock


class AttentionTests(unittest.TestCase):
    def test_uniform(self):
        self.assertEqual(attention([[0]],[[1],[2]],[[2],[4]]),[[3.]])

    def test_causal(self):
        self.assertEqual(attention([[0],[0]],[[1],[2]],[[2],[4]],True),[[2.],[3.]])

    def test_stability(self):
        self.assertEqual(attention([[1000000]],[[1000000],[-1000000]],[[3],[4]]),[[3.]])

    def test_invalid_shapes(self):
        for q,k,v in [([[1,2]],[[1]],[[1]]),([[1]],[[1],[2]],[[1]]),([],[[1]],[[1]])]:
            with self.assertRaises(ValueError): attention(q,k,v)
        with self.assertRaises(ValueError): attention([[1]],[[1],[2]],[[1],[2]],True)

    def test_positions(self):
        p=positional(2,4)
        self.assertEqual(p[0],[0.,1.,0.,1.]); self.assertAlmostEqual(p[1][0],math.sin(1))

    def test_normalization(self):
        x=layer_norm([1,2,3]); self.assertAlmostEqual(sum(x),0)
        self.assertAlmostEqual(sum(v*v for v in x)/3,1,places=4)
        self.assertEqual(layer_norm([2,2]),[0.,0.])

    def test_gelu(self):
        self.assertEqual(gelu(0),0); self.assertAlmostEqual(gelu(1),.841344746,places=8)

    def test_determinism(self):
        x=[[1,2,3,4],[2,3,4,5]]
        a=TransformerBlock(4,2).forward(x)
        self.assertEqual(a,TransformerBlock(4,2).forward(x))
        self.assertEqual([len(r) for r in a],[4,4])
        self.assertTrue(all(math.isfinite(v) for r in a for v in r))

    def test_prefix_invariance(self):
        m=TransformerBlock(4,2); x=[[1,2,3,4],[2,3,4,5]]
        self.assertEqual(m.forward(x),m.forward(x+[[9,8,7,6]])[:2])

    def test_invalid_block(self):
        for w,h in [(5,2),(0,1),(33,1),(4,0)]:
            with self.assertRaises(ValueError): TransformerBlock(w,h)
        with self.assertRaises(ValueError): TransformerBlock(4,2).forward([[1,2]])
        with self.assertRaises(ValueError): TransformerBlock(4,2).forward([[1,2,3,float('nan')]])

    def test_sequence_limit(self):
        with self.assertRaises(ValueError): TransformerBlock(4,2).forward([[0]*4]*65)

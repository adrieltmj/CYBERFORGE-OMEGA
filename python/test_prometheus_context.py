import json
import math
import unittest
from prometheus_context import ContextModel


class ContextTests(unittest.TestCase):
    def test_uniform(self):
        m=ContextModel(list('abc'))
        self.assertAlmostEqual(m.evaluate('abac')['perplexity'],3)

    def test_context_learning(self):
        m=ContextModel(list('abc'))
        trained=m.train('abac'*50,epochs=20)
        self.assertLess(trained.evaluate('bacabacaba')['perplexity'],1.1)
        self.assertGreater(trained.probabilities('ba')[2],.9)
        self.assertGreater(trained.probabilities('ca')[1],.9)
        self.assertAlmostEqual(m.evaluate('abac')['perplexity'],3)

    def test_determinism(self):
        m=ContextModel(list('abc'))
        self.assertEqual(m.train('abac'*5).state(),m.train('abac'*5).state())

    def test_restore(self):
        m=ContextModel(list('abc')).train('abac'*5)
        n=ContextModel.from_state(json.loads(json.dumps(m.state())))
        self.assertEqual(m.probabilities('ab'),n.probabilities('ab'))
        self.assertEqual(m.generate('ab'),n.generate('ab'))

    def test_generation(self):
        m=ContextModel(list('abc'))
        a=m.generate('ab',10,1)
        self.assertEqual(len(a),12)
        self.assertEqual(a,m.generate('ab',10,1))
        self.assertTrue(a.startswith('ab'))

    def test_loss(self):
        m=ContextModel(list('abc'))
        self.assertAlmostEqual(m.evaluate('abac')['loss'],math.log(3))
        self.assertAlmostEqual(sum(m.probabilities('ab')),1)

    def test_inputs(self):
        for vocab in ([],['a','a'],['aa','b']):
            with self.assertRaises(ValueError): ContextModel(vocab)
        m=ContextModel(list('abc'))
        for text in ('a','az'):
            with self.assertRaises(ValueError): m.probabilities(text)
        with self.assertRaises(ValueError): m.generate('ab',129)

    def test_work(self):
        with self.assertRaises(ValueError): ContextModel(list('abcdefghijklmnop'),4).train('a'*4096,epochs=200)

    def test_bad_state(self):
        s=ContextModel(list('abc')).state(); s['weights'][0]=float('nan')
        with self.assertRaises(ValueError): ContextModel.from_state(s)

    def test_settings(self):
        for kwargs in ({'epochs':0},{'rate':0},{'seed':-1}):
            with self.assertRaises(ValueError): ContextModel(list('abc')).train('abac',**kwargs)

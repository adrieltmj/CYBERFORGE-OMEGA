import json
import unittest
from prometheus_language import BigramModel


class LanguageTests(unittest.TestCase):
    def test_unicode(self):
        m = BigramModel.fit('été été')
        self.assertEqual(m.decode(m.encode('été')), 'été')

    def test_probabilities(self):
        m = BigramModel.fit('abababab')
        self.assertAlmostEqual(sum(m.probabilities('a')), 1.)
        self.assertGreater(m.probabilities('a')[1], .5)

    def test_heldout(self):
        m = BigramModel.fit('abc'*100)
        r = m.evaluate('bcabcab')
        self.assertEqual(r['tokens'], 6)
        self.assertLess(r['perplexity'], r['uniform_perplexity'])

    def test_generation(self):
        m = BigramModel.fit('abc'*100)
        a = m.generate('a', 20, 4)
        self.assertEqual(a, m.generate('a', 20, 4))
        self.assertEqual(len(a), 21)
        self.assertEqual(a[0], 'a')

    def test_roundtrip(self):
        m = BigramModel.fit('abcabc')
        restored = BigramModel.from_state(json.loads(json.dumps(m.state())))
        self.assertEqual(m, restored)
        self.assertEqual(m.generate('a'), restored.generate('a'))

    def test_unknown(self):
        m = BigramModel.fit('ab')
        with self.assertRaises(ValueError): m.encode('c')
        with self.assertRaises(ValueError): m.evaluate('ac')

    def test_limits(self):
        for text in ('', 'a', 'a'*32769, ''.join(chr(i) for i in range(65))):
            with self.assertRaises(ValueError): BigramModel.fit(text)
        m = BigramModel.fit('ab')
        with self.assertRaises(ValueError): m.generate('a', 257)

    def test_invalid_state(self):
        state = BigramModel.fit('ab').state()
        state['counts'][0][0] = -1
        with self.assertRaises(ValueError): BigramModel.from_state(state)

    def test_invalid_tokens(self):
        m = BigramModel.fit('ab')
        for ids in ([], [True], [2], [-1]):
            with self.assertRaises(ValueError): m.decode(ids)

    def test_single_character(self):
        m = BigramModel.fit('aaa')
        self.assertEqual(m.evaluate('aa')['perplexity'], 1.)
        self.assertEqual(m.generate('a', 2), 'aaa')

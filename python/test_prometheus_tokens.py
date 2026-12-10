import json
import unittest
from prometheus_tokens import BytePairTokenizer, Embeddings


class TokenTests(unittest.TestCase):
    def test_unicode(self):
        m=BytePairTokenizer.fit('bonjour été '*20)
        for text in ('bonjour été', '未知 🌍', ''):
            self.assertEqual(m.decode(m.encode(text)),text)

    def test_compression(self):
        text='banana banana '*30
        m=BytePairTokenizer.fit(text)
        self.assertLess(len(m.encode(text)),len(text.encode()))

    def test_determinism(self):
        self.assertEqual(BytePairTokenizer.fit('ababcdcd'*10).state(),BytePairTokenizer.fit('ababcdcd'*10).state())

    def test_restore(self):
        m=BytePairTokenizer.fit('abc '*20)
        n=BytePairTokenizer.from_state(json.loads(json.dumps(m.state())))
        self.assertEqual(m.encode('abc abc'),n.encode('abc abc'))

    def test_bad_merge(self):
        for pairs in ([(256,0)],[(True,0)],[(0,1),(0,1)]):
            with self.assertRaises(ValueError): BytePairTokenizer(pairs)

    def test_limits(self):
        with self.assertRaises(ValueError): BytePairTokenizer.fit('é'*4097)
        with self.assertRaises(ValueError): BytePairTokenizer.fit('abc',65)
        with self.assertRaises(ValueError): BytePairTokenizer().decode([256])

    def test_decode_budget(self):
        pairs=[(97,97)]+[(i,i) for i in range(256,268)]
        m=BytePairTokenizer(pairs)
        with self.assertRaises(ValueError): m.decode([268,268])


class EmbeddingTests(unittest.TestCase):
    def test_sparse_update(self):
        m=Embeddings(4,2); old=m.lookup([0,1,2])
        m.step([1,1],[[1,2],[3,4]],rate=.1)
        new=m.lookup([0,1,2])
        self.assertEqual(old[0],new[0]); self.assertEqual(old[2],new[2])
        self.assertAlmostEqual(new[1][0],old[1][0]-.4)
        self.assertAlmostEqual(new[1][1],old[1][1]-.6)

    def test_transactional(self):
        m=Embeddings(4,2); old=m.state()
        with self.assertRaises(ValueError): m.step([0,1],[[1,1],[float('nan'),1]])
        self.assertEqual(m.state(),old)

    def test_restore(self):
        m=Embeddings(4,2); m.step([1],[[1,1]])
        n=Embeddings.from_state(json.loads(json.dumps(m.state())))
        self.assertEqual(m.lookup([0,1]),n.lookup([0,1]))

    def test_copy(self):
        m=Embeddings(2,2); p=m.lookup([0]); p[0][0]=999
        self.assertNotEqual(p,m.lookup([0]))

    def test_invalid(self):
        with self.assertRaises(ValueError): Embeddings(321,2)
        m=Embeddings(4,2)
        with self.assertRaises(ValueError): m.lookup([True])
        with self.assertRaises(ValueError): m.step([0],[[1]])

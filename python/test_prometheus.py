import json
import unittest
from prometheus import Classifier

X = [[0,0],[0,1],[1,0],[1,1]]
Y = [0,1,1,0]


class NeuralTests(unittest.TestCase):
    def test_xor(self):
        model = Classifier(2, 4)
        report = model.train(X,Y,epochs=2000,rate=.2)
        self.assertEqual(report['after']['accuracy'],1.)
        self.assertLess(report['after']['loss'],.05)
        self.assertLess(report['after']['loss'],report['before']['loss'])

    def test_determinism(self):
        a,b = Classifier(2),Classifier(2)
        self.assertEqual(a.train(X,Y,epochs=20),b.train(X,Y,epochs=20))
        self.assertEqual(a.state(),b.state())

    def test_roundtrip(self):
        a = Classifier(2)
        a.train(X,Y,epochs=20)
        b = Classifier.from_state(json.loads(json.dumps(a.state(),allow_nan=False)))
        self.assertEqual([a.predict(x) for x in X],[b.predict(x) for x in X])

    def test_copy(self):
        a = Classifier(2)
        state = a.state()
        state['w'][0][0] = 999
        self.assertNotEqual(state,a.state())

    def test_invalid_input(self):
        a = Classifier(2)
        for row in ([1], [float('nan'),1], [True,1], [11,0]):
            with self.subTest(row=row), self.assertRaises(ValueError):
                a.predict(row)

    def test_labels(self):
        with self.assertRaises(ValueError):
            Classifier(2).train(X,[0,1,2,0])

    def test_work_budget(self):
        with self.assertRaises(ValueError):
            Classifier(32,32).train([[0]*32]*512,[0]*512,epochs=3000)

    def test_state_validation(self):
        a = Classifier(2).state()
        a['v'][0] = float('inf')
        with self.assertRaises(ValueError):
            Classifier.from_state(a)

    def test_evaluate_does_not_train(self):
        a = Classifier(2)
        state = a.state()
        a.evaluate(X,Y)
        self.assertEqual(a.state(),state)

    def test_rate(self):
        with self.assertRaises(ValueError):
            Classifier(2).train(X,Y,rate=0)

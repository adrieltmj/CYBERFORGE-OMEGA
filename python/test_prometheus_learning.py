import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from prometheus import Classifier
from prometheus_learning import fit, ModelRegistry

X = [[-2],[-1],[1],[2]]
Y = [0,0,1,1]
V = [[-1.5],[-.5],[.5],[1.5]]
Z = [0,0,1,1]

class LearningTests(unittest.TestCase):
    def test_validation_improvement(self):
        m = Classifier(1)
        original = m.state()
        best, r = fit(m,X,Y,V,Z)
        self.assertLess(r['best_validation']['loss'],r['initial_validation']['loss'])
        self.assertEqual(best.evaluate(V,Z),r['best_validation'])
        self.assertEqual(m.state(),original)

    def test_deterministic(self):
        a,r = fit(Classifier(1),X,Y,V,Z,epochs=20)
        b,s = fit(Classifier(1),X,Y,V,Z,epochs=20)
        self.assertEqual((a.state(),r),(b.state(),s))

    def test_early_stop(self):
        m = Classifier(1)
        best,r = fit(m,X,Y,V,Z,epochs=10,patience=2,min_delta=1.)
        self.assertTrue(r['early_stopped'])
        self.assertEqual(r['epochs_run'],2)
        self.assertEqual(best.state(),m.state())

    def test_overlap(self):
        with self.assertRaises(ValueError):
            fit(Classifier(1),X,Y,X,Y)

    def test_budget(self):
        with self.assertRaises(ValueError):
            fit(Classifier(32,32),[[0]*32]*512,[0]*512,[[1]*32],[1],epochs=3000)

    def test_invalid_settings(self):
        with self.assertRaises(ValueError):
            fit(Classifier(1),X,Y,V,Z,rate=0)

class RegistryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/'models.sqlite'
        self.reg = ModelRegistry(self.path)

    def test_roundtrip(self):
        model = Classifier(1)
        key = self.reg.save(model)
        self.assertEqual(key,self.reg.save(model))
        self.assertEqual(ModelRegistry(self.path).load(key).state(),model.state())

    def test_compare(self):
        model = Classifier(1)
        first = self.reg.save(model)
        best,_ = fit(model,X,Y,V,Z)
        second = self.reg.save(best)
        result = self.reg.compare(first,second,V,Z)
        self.assertLess(result['second']['loss'],result['first']['loss'])

    def test_corruption(self):
        key = self.reg.save(Classifier(1))
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE models SET state='{}'")
        with self.assertRaises(ValueError):
            self.reg.load(key)

    def test_missing(self):
        with self.assertRaises(KeyError):
            self.reg.load('0'*64)

    def test_capacity(self):
        for seed in range(64):
            self.reg.save(Classifier(1,seed=seed))
        with self.assertRaises(ValueError):
            self.reg.save(Classifier(1,seed=64))

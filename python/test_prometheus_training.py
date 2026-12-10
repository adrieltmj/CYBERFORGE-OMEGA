import unittest
from prometheus import Classifier
from prometheus_training import Standardizer, mean_shift, train_adam, _pack, _unpack, _gradient

X = [[0,0],[0,1],[1,0],[1,1]]
Y = [0,1,1,0]

class TrainingTests(unittest.TestCase):
    def test_xor(self):
        m = Classifier(2)
        original = m.state()
        trained,r = train_adam(m,X,Y,epochs=500)
        self.assertEqual(r['after']['accuracy'],1.)
        self.assertLess(r['after']['loss'],.05)
        self.assertEqual(r['metrics']['f1'],1.)
        self.assertEqual(m.state(),original)
        self.assertEqual(trained.evaluate(X,Y),r['after'])

    def test_gradient(self):
        m=Classifier(2); p=_pack(m); g=_gradient(m,[.4,.7],1)
        for j in range(len(p)):
            a,b=p[:],p[:]; a[j]+=1e-5; b[j]-=1e-5
            _unpack(m,a); plus=m.evaluate([[.4,.7]],[1])['loss']
            _unpack(m,b); minus=m.evaluate([[.4,.7]],[1])['loss']
            self.assertAlmostEqual(g[j],(plus-minus)/2e-5,places=7)

    def test_determinism(self):
        a,r=train_adam(Classifier(2),X,Y,epochs=20,batch_size=3)
        b,s=train_adam(Classifier(2),X,Y,epochs=20,batch_size=3)
        self.assertEqual((a.state(),r),(b.state(),s))
        self.assertEqual(r['optimizer_steps'],40)

    def test_regularization(self):
        _,r=train_adam(Classifier(2),X,Y,epochs=20,l2=.1)
        self.assertEqual(r['epochs'],20)

    def test_invalid_settings(self):
        for kw in ({'rate':0},{'batch_size':0},{'l2':-1},{'epochs':0}):
            with self.assertRaises(ValueError): train_adam(Classifier(2),X,Y,**kw)

    def test_budget(self):
        with self.assertRaises(ValueError): train_adam(Classifier(32,32),[[0]*32]*512,[0]*512,epochs=3000)

    def test_standardization(self):
        s=Standardizer([[1,5],[3,5]])
        self.assertEqual(s.transform([[1,5],[3,5]]),[[-1.,0.],[1.,0.]])
        self.assertEqual(s.transform([[2,6]]),[[0.,1.]])

    def test_feature_validation(self):
        for rows in ([],[[1],[1,2]],[[float('nan')]]):
            with self.assertRaises(ValueError): Standardizer(rows)
        with self.assertRaises(ValueError): Standardizer([[1,2]]).transform([[1]])

    def test_shift(self):
        self.assertEqual(mean_shift([[0],[2]],[[2],[4]]),[{'shift':2.,'flag':True}])
        self.assertFalse(mean_shift([[0],[2]],[[0],[2]])[0]['flag'])

    def test_constant_shift(self):
        self.assertEqual(mean_shift([[1]],[[2]]),[{'shift':None,'flag':True}])
        self.assertEqual(mean_shift([[1]],[[1]]),[{'shift':0.,'flag':False}])

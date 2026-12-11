import unittest
from unittest.mock import Mock
from omega_neural_transformer import Transformer,architecture,prepare,train,predict
from omega_cpu_policy import AdmissionPaused

def example():
    return dict(config=dict(vocab=4,width=4,heads=2,layers=1,ff=8,context=8),
                seed=42,epochs=15,rate=.02,
                train=[dict(tokens=[i,(i+1)%4],target=(i+2)%4) for i in range(4)],
                validation=[dict(tokens=[0,1,2],target=3),dict(tokens=[1,2,3],target=0)])

class TransformerTests(unittest.TestCase):
    def test_causal_prefix_and_probability(self):
        c=example()['config'];c['layers']=2;m=Transformer(c)
        a=m.predict([0,1]);b=m.predict([0,1,3,2])
        for x,y in zip(a,b):
            for u,v in zip(x,y):self.assertAlmostEqual(u,v,places=12)
            self.assertAlmostEqual(sum(x),1,places=12)
    def test_gradient_finite_difference(self):
        m=Transformer(example()['config']);loss,g=m.graph([0,1],2)
        self.assertEqual(len(g),len(m.weights))
        for i in [0,16,31,70,len(g)-1]:
            w=m.weights[i];eps=1e-5
            m.weights[i]=w+eps;a=m.graph([0,1],2)[0]
            m.weights[i]=w-eps;b=m.graph([0,1],2)[0]
            m.weights[i]=w
            self.assertAlmostEqual(g[i],(a-b)/(2*eps),places=5)
    def test_training_and_inference(self):
        s=example();p=prepare(s);r=train(s,p['training_sha256'],True)
        self.assertFalse(p['executed']);self.assertTrue(r['weights_changed'])
        self.assertEqual(r['optimizer_steps'],60)
        self.assertLess(r['after']['train']['cross_entropy'],r['before']['train']['cross_entropy'])
        self.assertEqual(r['artifact']['config'],s['config'])
        self.assertEqual(len(predict(r['artifact'],[0,1])['probabilities']),2)
        self.assertFalse(r['validation_used_for_gradient'])
        self.assertFalse(r['persisted'])
    def test_overlap_and_invalid_architecture(self):
        s=example();s['validation'][0]['tokens']=[0,1]
        with self.assertRaises(ValueError):prepare(s)
        c=example()['config'];c['heads']=3
        with self.assertRaises(ValueError):architecture(c)
    def test_consent_and_hash(self):
        s=example();p=prepare(s);gate=Mock()
        with self.assertRaises(ValueError):train(s,p['training_sha256'],False,admit=gate)
        s['epochs']=16
        with self.assertRaises(ValueError):train(s,p['training_sha256'],True,admit=gate)
        gate.assert_not_called()
    def test_partial_and_artifact_integrity(self):
        s=example();p=prepare(s)
        r=train(s,p['training_sha256'],True,admit=Mock(side_effect=[None]*7+[AdmissionPaused('pressure')]))
        self.assertTrue(r['resource_paused']);self.assertEqual(r['optimizer_steps'],1)
        a=r['artifact'];self.assertFalse(a['training_complete'])
        a['weights'][0]+=1
        with self.assertRaises(ValueError):predict(a,[0,1])

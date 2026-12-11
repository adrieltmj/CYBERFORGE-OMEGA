import copy
import unittest
from omega_genesis_model import preview_model,evaluate_model,parse_model
from omega_workbench import canonical

def model():
    return dict(title='Force',variables=[dict(name='a',lower='0',upper='10',unit='m/s^2')],
                parameters=[dict(name='m',value='3/2',unit='kg')],
                equations=[dict(name='F',expr=['mul',['var','m'],['var','a']],unit='N'),
                           dict(name='twice',expr=['mul',['var','F'],['const',2]],unit='N')],
                outputs=['F','twice'])

class ModelTests(unittest.TestCase):
    def test_exact_equation_graph(self):
        m=model();p=preview_model(m)
        r=evaluate_model(m,[{'a':'1/2'},{'a':3}],p['model_sha256'],True)
        self.assertEqual(r['rows'][0]['outputs'],{'F':'3/4','twice':'3/2'})
        self.assertEqual(r['rows'][1]['outputs']['F'],'9/2')
        self.assertFalse(r['unit_labels_checked'])
        self.assertFalse(r['scientific_validity_proven'])
    def test_consent_binding_and_domain(self):
        m=model();p=preview_model(m)
        with self.assertRaises(ValueError):evaluate_model(m,[{'a':1}],p['model_sha256'],False)
        with self.assertRaises(ValueError):evaluate_model(m,[{'a':11}],p['model_sha256'],True)
        m['parameters'][0]['value']='2'
        with self.assertRaises(ValueError):evaluate_model(m,[{'a':1}],p['model_sha256'],True)
    def test_undefined_point(self):
        m=model();m['equations'][0]['expr']=['div',['var','m'],['var','a']]
        p=preview_model(m);r=evaluate_model(m,[{'a':0},{'a':1}],p['model_sha256'],True)
        self.assertIsNone(r['rows'][0]['outputs'])
        self.assertEqual(r['rows'][1]['outputs']['F'],'3/2')
        self.assertFalse(r['all_points_defined'])
    def test_reject_unregistered_and_forward_reference(self):
        for expr in (['exec','print(1)'],['var','twice'],['pow',['var','a'],999],['const',1.5]):
            m=model();m['equations'][0]['expr']=expr
            with self.assertRaises(ValueError):preview_model(m)
    def test_limits_and_strict_json(self):
        m=model();p=preview_model(m)
        with self.assertRaises(ValueError):evaluate_model(m,[{'a':1}]*33,p['model_sha256'],True)
        expr=['const',1]
        for _ in range(14):expr=['neg',expr]
        m['equations'][0]['expr']=expr
        with self.assertRaises(ValueError):preview_model(m)
        for text in ('{"a":1,"a":2}','[NaN]','[1e999]'):
            with self.assertRaises(ValueError):parse_model(text)
    def test_hypothesis_binding(self):
        m=model();p=preview_model(m,'a'*64)
        self.assertEqual(parse_model(canonical(m)),m)
        with self.assertRaises(ValueError):evaluate_model(m,[{'a':1}],p['model_sha256'],True,'b'*64)
        self.assertEqual(evaluate_model(m,[{'a':1}],p['model_sha256'],True,'a'*64)['hypothesis_id'],'a'*64)

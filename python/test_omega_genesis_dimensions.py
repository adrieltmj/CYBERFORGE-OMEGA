import unittest
from omega_genesis_dimensions import parse_unit,check_dimensions,evaluate_physical
from omega_genesis_model import preview_model,evaluate_model

def model():
    return dict(title='Force',variables=[dict(name='a',lower='0',upper='10',unit='m/s^2')],
                parameters=[dict(name='m',value='3/2',unit='kg')],
                equations=[dict(name='F',expr=['mul',['var','m'],['var','a']],unit='N'),
                           dict(name='twice',expr=['mul',['var','F'],['const',2]],unit='kg*m*s^-2')],
                outputs=['F','twice'])

class DimensionTests(unittest.TestCase):
    def test_coherent_si(self):
        self.assertEqual(parse_unit('N'),parse_unit('kg*m/s^2'))
        self.assertEqual(parse_unit('J'),parse_unit('N*m'))
        self.assertEqual(parse_unit('Pa'),parse_unit('N/m^2'))
        self.assertEqual(parse_unit('W'),parse_unit('J/s'))
        self.assertEqual(parse_unit('rad/s'),parse_unit('Hz'))
    def test_unsupported_scale_and_syntax(self):
        for u in ('cm','g','kN','degC','m/(s^2)','m//s','m^9','m s','N*',''):
            with self.subTest(unit=u),self.assertRaises(ValueError):parse_unit(u)
    def test_correct_model_and_exact_calculation(self):
        m=model();r=check_dimensions(m)
        self.assertTrue(r['all_consistent'])
        self.assertFalse(r['executed'])
        out=evaluate_physical(m,[{'a':'1/2'}],r['model_sha256'],r['sha256'],True)
        self.assertEqual(out['rows'][0]['outputs']['F'],'3/4')
        self.assertTrue(out['dimensionally_consistent'])
        self.assertFalse(out['scientific_validity_proven'])
    def test_inconsistent_addition_and_dependency(self):
        m=model();m['equations'][0]['expr']=['add',['var','m'],['var','a']]
        r=check_dimensions(m)
        self.assertFalse(r['all_consistent'])
        self.assertEqual(r['checks'][2]['status'],'addition_or_subtraction_dimension_mismatch')
        self.assertEqual(r['checks'][3]['status'],'dependency_not_checked')
        with self.assertRaises(ValueError):evaluate_physical(m,[{'a':1}],r['model_sha256'],r['sha256'],True)
    def test_declared_output_mismatch_and_unknown_units(self):
        m=model();m['equations'][0]['unit']='J'
        self.assertEqual(check_dimensions(m)['checks'][2]['status'],'output_dimension_mismatch')
        m=model();m['variables'][0]['unit']='cm/s^2'
        r=check_dimensions(m)
        self.assertEqual(r['checks'][0]['status'],'unsupported_unit')
        self.assertFalse(r['all_consistent'])
    def test_exact_binding_and_consent(self):
        m=model();r=check_dimensions(m,'a'*64)
        with self.assertRaises(ValueError):evaluate_physical(m,[{'a':1}],r['model_sha256'],r['sha256'],False,'a'*64)
        with self.assertRaises(ValueError):evaluate_physical(m,[{'a':1}],r['model_sha256'],r['sha256'],True,'b'*64)
        with self.assertRaises(ValueError):evaluate_physical(m,[{'a':1}],r['model_sha256'],'wrong',True,'a'*64)
    def test_division_and_power(self):
        m=model();m['equations']=[dict(name='square',expr=['pow',['var','a'],2],unit='m^2/s^4'),
                                   dict(name='ratio',expr=['div',['var','square'],['var','square']],unit='1')]
        m['outputs']=['ratio']
        r=check_dimensions(m);self.assertTrue(r['all_consistent'])
        out=evaluate_physical(m,[{'a':0},{'a':1}],r['model_sha256'],r['sha256'],True)
        self.assertFalse(out['all_points_defined'])
        self.assertEqual(out['rows'][1]['outputs']['ratio'],'1')
    def test_long_decimal_normalization_idempotent(self):
        m=model();m['parameters'][0]['value']='1.'+'0'*100+'1'
        p=preview_model(m);q=preview_model(p['model'])
        self.assertEqual(p['model_sha256'],q['model_sha256'])
        out=evaluate_model(p['model'],[{'a':1}],p['model_sha256'],True)
        self.assertTrue(out['all_points_defined'])

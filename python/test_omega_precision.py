import unittest
from decimal import Decimal,localcontext
from omega_precision import rational_polynomial,rational_interpolate,rational_linear_system,decimal_sqrt
from omega_workbench import run_plan,verify_report


class PrecisionTests(unittest.TestCase):
    def test_polynomial(self):
        r=rational_polynomial(['1/3',1],'multiply',['1/3',-1])
        self.assertEqual(r['coefficients'],['1/9','0','-1'])
        self.assertEqual(r['expression'],'-x^2 + 1/9')
        self.assertEqual(rational_polynomial([0,0,3],'derivative',order=2)['coefficients'],['6'])
        self.assertEqual(rational_polynomial(['1/3',2],'integral')['coefficients'],['0','1/3','1'])
        self.assertIsNone(rational_polynomial([1],'derivative')['degree'])

    def test_interpolation(self):
        r=rational_interpolate([[0,1],[1,3],[2,7]])
        self.assertEqual(r['coefficients'],['1','1','1'])
        self.assertEqual(r['points_verified'],3)
        self.assertEqual(rational_interpolate([['1/2','3/7']])['coefficients'],['3/7'])
        with self.assertRaises(ValueError): rational_interpolate([[1,2],['1/1',3]])

    def test_linear_exact(self):
        r=rational_linear_system([[2,1],[1,3]],[1,1])
        self.assertEqual(r['solution'],['2/5','1/5'])
        self.assertEqual(r['residual'],'0')
        with self.assertRaises(ValueError): rational_linear_system([[1,2],[2,4]],[1,2])

    def test_decimal(self):
        r=decimal_sqrt('2',256)
        self.assertEqual(len(Decimal(r['value']).as_tuple().digits),256)
        with localcontext() as ctx:
            ctx.prec=540
            self.assertLess(abs(Decimal(r['value'])**2-2),Decimal('1e-254'))
        self.assertTrue(decimal_sqrt('0.25',80)['exact'])
        with self.assertRaises(ValueError): decimal_sqrt('2',257)

    def test_rejections(self):
        for value in ['1/0','1e999999','__import__("os")',True,1.5]:
            with self.assertRaises(ValueError): rational_polynomial([value],'derivative')
        with self.assertRaises(ValueError): rational_polynomial([1]*65,'multiply',[1,1])
        with self.assertRaises(ValueError): rational_polynomial([1]*65,'integral')
        with self.assertRaises(ValueError): rational_polynomial([1],'derivative',order=9)

    def test_plan(self):
        p=[dict(id='create',operation='rational_interpolate',parameters=dict(points=[[0,1],[1,3],[2,7]]))]
        r=run_plan(p)
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['result']['coefficients'],['1','1','1'])

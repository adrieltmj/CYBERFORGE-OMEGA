import unittest
from decimal import Decimal, ROUND_DOWN, localcontext
from fractions import Fraction
from unittest.mock import patch
from omega_precision import decimal_polynomial
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report


class PrecisionTests(unittest.TestCase):
    def test_exact_decimal(self):
        r = decimal_polynomial(['0.1','0.2','0.3'],'0.5')
        self.assertEqual(Decimal(r['value']),Decimal('0.275'))
        self.assertEqual(Decimal(r['derivative']),Decimal('0.5'))
        self.assertFalse(r['value_inexact'])
        self.assertFalse(r['derivative_inexact'])

    def test_precision_flags(self):
        x = '0.123456789012345678901234567890123456789'
        low = decimal_polynomial(['0','1'],x,16)
        high = decimal_polynomial(['0','1'],x,128)
        self.assertEqual(low['value'],'0.1234567890123457')
        self.assertTrue(low['value_inexact'])
        self.assertEqual(high['value'],x)
        self.assertFalse(high['value_inexact'])

    def test_half_even_context(self):
        with localcontext() as ctx:
            ctx.prec = 3
            ctx.rounding = ROUND_DOWN
            flags = dict(ctx.flags)
            for x,expected in (('1.2345678901234565','1.234567890123456'),
                               ('1.2345678901234575','1.234567890123458')):
                result = decimal_polynomial([x],'0',16)
                self.assertEqual(result['value'],expected)
                self.assertTrue(result['value_inexact'])
            self.assertEqual(ctx.prec,3)
            self.assertEqual(ctx.rounding,ROUND_DOWN)
            self.assertEqual(dict(ctx.flags),flags)

    def test_independent_power_sum(self):
        a,x = ['1.23','-4.56','7.89','0.001'],'-0.125'
        result = decimal_polynomial(a,x,128)
        point = Fraction(x)
        self.assertEqual(Fraction(result['value']),sum(Fraction(v)*point**i for i,v in enumerate(a)))
        self.assertEqual(Fraction(result['derivative']),sum(i*Fraction(v)*point**(i-1) for i,v in enumerate(a) if i))

    def test_limits(self):
        for a in (1,1.0,True,'NaN','Infinity','1e3','1/3',' 1','1_0','1000001','0.'+'1'*57):
            with self.assertRaises(ValueError): decimal_polynomial([a],'1')
        for p in (True,15,129,16.0):
            with self.assertRaises(ValueError): decimal_polynomial(['1'],'1',p)
        with self.assertRaises(ValueError): decimal_polynomial(['1']*17,'1')
        with self.assertRaises(ValueError): decimal_polynomial(['1'],'11')
        with patch('omega_precision.MAX_RATIONAL_BITS',2):
            with self.assertRaises(ValueError): decimal_polynomial(['0','1'],'0.125')

    def test_degree_and_catalogue(self):
        r = decimal_polynomial(['0']*15+['1'],'10',128)
        self.assertEqual(Decimal(r['value']),Decimal('1000000000000000'))
        self.assertEqual(Decimal(r['derivative']),Decimal('1500000000000000'))
        example = next(o['example'] for m in catalog()['modules'] for o in m['operations']
                       if o['name']=='decimal_polynomial')
        result = run_plan([example])
        self.assertTrue(verify_report(result))
        self.assertEqual(result['report']['results'][0]['status'],'ok')

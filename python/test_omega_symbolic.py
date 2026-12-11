import unittest
from fractions import Fraction
from unittest.mock import patch
from omega_symbolic import polynomial_symbolic, polynomial_division
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report


class SymbolicTests(unittest.TestCase):
    def test_derivative_primitive(self):
        a = [1,-2,3,1,0]
        r = polynomial_symbolic(a)
        self.assertEqual(r['degree'],3)
        self.assertEqual(r['coefficients'],['1','-2','3','1'])
        self.assertEqual(r['derivative'],['-2','6','3'])
        self.assertEqual(r['antiderivative'],['0','1','-1','1','1/4'])
        self.assertEqual(a,[1,-2,3,1,0])

    def test_zero_constant(self):
        self.assertEqual(polynomial_symbolic([0,0])['degree'],-1)
        self.assertEqual(polynomial_symbolic([0])['antiderivative'],['0'])
        self.assertEqual(polynomial_symbolic([7])['derivative'],['0'])

    def test_exact_division(self):
        r = polynomial_division([-1,0,1],[-1,1])
        self.assertEqual(r['quotient'],['1','1'])
        self.assertEqual(r['remainder'],['0'])
        r = polynomial_division([1,0,1],[1,2])
        self.assertEqual(r['quotient'],['-1/4','1/2'])
        self.assertEqual(r['remainder'],['5/4'])

    def test_independent_identity(self):
        for a,b in (([0],[2]),([1],[1,1]),([3,2,1],[2]),([1,-3,0,4,1],[1,2,3]),([1]*16,[2,3,5])):
            result = polynomial_division(a,b)
            q = list(map(Fraction,result['quotient']))
            r = list(map(Fraction,result['remainder']))
            rebuilt = [Fraction(0)]*max(len(q)+len(b)-1,len(r),len(a))
            for i,u in enumerate(q):
                for j,v in enumerate(b):
                    rebuilt[i+j] += u*v
            for i,v in enumerate(r):
                rebuilt[i] += v
            self.assertEqual(rebuilt,[*map(Fraction,a)]+[0]*(len(rebuilt)-len(a)))
            self.assertLess(result['remainder_degree'],len(b)-1)

    def test_limits(self):
        for a in ([],[1]*17,[True],[1.0],['1/2'],[1000001]):
            with self.assertRaises(ValueError): polynomial_symbolic(a)
        with self.assertRaises(ValueError): polynomial_division([1],[0,0])
        with patch('omega_symbolic.MAX_RATIONAL_BITS',2):
            with self.assertRaises(ValueError): polynomial_division([1,1],[3,4])

    def test_catalogue_report(self):
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations']
                    if o['name'] in ('polynomial_symbolic','polynomial_division')]
        self.assertEqual(len(examples),2)
        for example in examples:
            result = run_plan([example])
            self.assertTrue(verify_report(result))
            self.assertEqual(result['report']['results'][0]['status'],'ok')

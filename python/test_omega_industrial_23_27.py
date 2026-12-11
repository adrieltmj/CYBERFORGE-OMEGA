import hashlib
import unittest
from fractions import Fraction
from omega_certified_math import rational_definite_integral,rational_root_bracket,certified_sqrt
from omega_analytic_physics import oscillator_analytic
from omega_oracle import audit_report
from omega_workbench import run_plan,canonical
from omega_catalog import EXAMPLES

class ScientificPrecisionTests(unittest.TestCase):
    def test_exact_integral_reversal(self):
        self.assertEqual(rational_definite_integral(['1/3',0,1],0,1)['integral'],'2/3')
        self.assertEqual(rational_definite_integral(['1/3',0,1],1,0)['integral'],'-2/3')
    def test_root_enclosure_and_endpoint(self):
        r=rational_root_bracket([-2,0,1],1,2)
        lo,hi=Fraction(r['lower']),Fraction(r['upper'])
        self.assertLessEqual(lo*lo,2)
        self.assertGreaterEqual(hi*hi,2)
        self.assertTrue(r['converged'])
        self.assertFalse(r['uniqueness_proven'])
        self.assertTrue(rational_root_bracket([-1,1],1,2)['exact_root'])
        with self.assertRaises(ValueError): rational_root_bracket([0],1,2)
    def test_root_iteration_limit(self):
        self.assertFalse(rational_root_bracket([-2,0,1],1,2,max_iterations=1)['converged'])
    def test_sqrt_certification(self):
        for digits in (1,32,256):
            r=certified_sqrt('2',digits)
            lo,hi=Fraction(r['lower']),Fraction(r['upper'])
            self.assertLessEqual(lo*lo,2)
            self.assertGreaterEqual(hi*hi,2)
            self.assertLessEqual(hi-lo,Fraction(1,10**digits))
        self.assertTrue(certified_sqrt('9/4')['exact'])
        with self.assertRaises(ValueError): certified_sqrt('-1')
    def test_analytic_oscillator(self):
        import math
        r=oscillator_analytic(1,4,1,0,math.pi/4)
        self.assertAlmostEqual(r['position_m'],0,places=12)
        self.assertAlmostEqual(r['velocity_m_s'],-2,places=12)
        self.assertAlmostEqual(r['initial_energy_j'],r['final_energy_j'],places=12)
    def test_registered_operations_and_oracle(self):
        for op in ('rational_definite_integral','rational_root_bracket','certified_sqrt','oscillator_analytic'):
            with self.subTest(operation=op):
                report=run_plan([dict(id='a',operation=op,parameters=EXAMPLES[op])])
                self.assertEqual(report['report']['results'][0]['status'],'ok')
                self.assertTrue(audit_report(report)['all_operations_checked_and_pass'])
    def test_forged_enclosure_with_valid_hash(self):
        report=run_plan([dict(id='a',operation='certified_sqrt',parameters={'value':2})])
        result=report['report']['results'][0]['result']
        result.update(lower='1',upper='1',width='0',exact=True)
        report['sha256']=hashlib.sha256(canonical(report['report']).encode()).hexdigest()
        self.assertFalse(audit_report(report)['all_operations_checked_and_pass'])

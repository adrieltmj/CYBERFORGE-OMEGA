"""Reference values and bounded polynomial solver regression tests."""
import math
import unittest
from omega_newton import polynomial_derivatives, polynomial_integral, polynomial_root
from omega_workbench import run_plan, verify_report
from omega_catalog import catalog


class NewtonTests(unittest.TestCase):
    def test_derivatives(self):
        self.assertEqual(polynomial_derivatives([1,2,3],2),
                         dict(value=17.,derivative=14.,second_derivative=6.))
        self.assertEqual(polynomial_derivatives([7],0)['second_derivative'], 0)

    def test_integral_and_refinement(self):
        r = polynomial_integral([0,0,1],0,1)
        self.assertAlmostEqual(r['integral'], 1/3, places=14)
        self.assertAlmostEqual(polynomial_integral([0,0,1],1,0)['integral'], -1/3)
        a = polynomial_integral([0,0,0,0,1],0,1,4)
        b = polynomial_integral([0,0,0,0,1],0,1,8)
        self.assertLess(abs(b['integral']-.2), abs(a['integral']-.2))
        self.assertAlmostEqual(b['estimated_error'], abs(b['integral']-.2), places=14)

    def test_root_and_bracket(self):
        r = polynomial_root([-2,0,1],1,2)
        self.assertTrue(r['converged'])
        self.assertAlmostEqual(r['root'], math.sqrt(2), places=7)
        self.assertGreater(r['newton_steps'], 0)
        self.assertLessEqual(r['bracket'][0], math.sqrt(2))
        self.assertGreaterEqual(r['bracket'][1], math.sqrt(2))
        self.assertEqual(polynomial_root([-1,1],1,2)['root'],1)
        self.assertFalse(polynomial_root([-2,0,1],1,2,max_iterations=1)['converged'])

    def test_invalid_configuration(self):
        for call in (lambda: polynomial_root([1,0,1],-1,1),
                     lambda: polynomial_root([-2,0,1],2,1),
                     lambda: polynomial_root([-2,0,1],1,2,tolerance=True),
                     lambda: polynomial_integral([1],0,1,3),
                     lambda: polynomial_integral([1],0,1,514),
                     lambda: polynomial_derivatives([1]*25,1),
                     lambda: polynomial_derivatives([1],float('nan'))):
            with self.assertRaises(ValueError): call()

    def test_catalogue_workflow(self):
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations']
                    if o['name'] in ('polynomial_derivatives','polynomial_integral','polynomial_root')]
        self.assertEqual(len(examples),3)
        for example in examples:
            report = run_plan([example])
            self.assertTrue(verify_report(report))
            self.assertEqual(report['report']['results'][0]['status'],'ok')

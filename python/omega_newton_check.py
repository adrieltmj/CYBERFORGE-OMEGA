"""Explicit, bounded reference checks for the NEWTON scientific workbench."""
import copy
import json
import math

# Independent analytic fixtures: operation, parameters, expected fields.
# Numeric expectations are (expected_value, absolute_tolerance).
# Strings and booleans are exact; lists/objects specify checked subfields.
REFERENCES = (
    ('polynomial', {'coefficients':[1,2,3], 'x':2},
     {'value':(17,1e-10), 'derivative':(14,1e-10)}),
    ('linear_system', {'matrix':[[0,2],[3,4]], 'rhs':[4,11]},
     {'solution':[(1,1e-10),(2,1e-10)], 'residual_inf':(0,1e-10)}),
    ('linear_system_many', {'matrix':[[0,2],[3,4]], 'right_sides':[[4,11],[2,10]]},
     {'solutions':[[(1,1e-10),(2,1e-10)],[(2,1e-10),(1,1e-10)]]}),
    ('exact_polynomial', {'coefficients':[1,2,3], 'numerator':1, 'denominator':2},
     {'value':'11/4', 'derivative':'5'}),
    ('polynomial_symbolic', {'coefficients':[1,-2,3]},
     {'derivative':['-2','6'], 'antiderivative':['0','1','-1','1']}),
    ('polynomial_division', {'dividend':[-1,0,1], 'divisor':[-1,1]},
     {'quotient':['1','1'], 'remainder':['0']}),
    ('decimal_polynomial', {'coefficients':['0.1','0.2','0.3'], 'x':'0.5'},
     {'value':'0.275', 'derivative':'0.5', 'value_inexact':False}),
    ('affine_ode', {'initial':1, 'rate':-1, 'forcing':2, 'duration':2},
     {'value':(2-math.exp(-2),1e-6), 'reached_end':True}),
    ('poisson_grid', {'boundary':[[0,0,0],[0,0,0],[0,0,0]],
                      'source':[[0,0,0],[0,4,0],[0,0,0]]},
     {'values':[[(0,1e-9)]*3,[(0,1e-9),(1,1e-8),(0,1e-9)],[(0,1e-9)]*3],
      'converged':True}),
    ('polynomial_derivatives', {'coefficients':[1,2,3], 'x':2},
     {'value':(17,1e-10), 'derivative':(14,1e-10), 'second_derivative':(6,1e-10)}),
    ('polynomial_integral', {'coefficients':[0,0,1], 'lower':0, 'upper':1},
     {'integral':(1/3,1e-12)}),
    ('polynomial_root', {'coefficients':[-2,0,1], 'lower':1, 'upper':2},
     {'root':(math.sqrt(2),1e-8), 'converged':True}),
    ('least_squares', {'matrix':[[1,0],[1,1],[1,2]], 'rhs':[2,5,8]},
     {'solution':[(2,1e-10),(3,1e-10)], 'residual_l2':(0,1e-10)}),
    ('linear_interpolate', {'x':[0,1,3], 'y':[1,3,7], 'points':[.5,2]},
     {'predictions':[(2,1e-12),(5,1e-12)], 'integral':(12,1e-12)}),
    ('natural_cubic_spline', {'x':[0,1,2], 'y':[0,1,0], 'points':[.5,1.5]},
     {'predictions':[(.6875,1e-12)]*2, 'integral':(1.25,1e-12)}),
    ('symmetric_eigen', {'matrix':[[2,1],[1,2]]},
     {'eigenvalues':[(1,1e-10),(3,1e-10)], 'scaled_residual_max':(0,1e-10)}),
    ('compact_svd', {'matrix':[[3,0],[0,2]]},
     {'singular_values':[(3,1e-10),(2,1e-10)], 'rank':(2,0)}),
    ('pseudo_inverse', {'matrix':[[4,0],[0,2]]},
     {'values':[[(.25,1e-10),(0,1e-10)],[(0,1e-10),(.5,1e-10)]]}),
    ('matrix_diagnostics', {'matrix':[[4,0],[0,2]]},
     {'rank':(2,0), 'condition_2':(2,1e-10), 'full_rank':True}),
    ('quadratic_minimize', {'matrix':[[4,1],[1,3]], 'rhs':[1,2]},
     {'solution':[(1/11,1e-8),(7/11,1e-8)], 'converged':True}),
    ('box_quadratic_minimize', {'matrix':[[4,1],[1,3]], 'rhs':[3,2],
                                'lower':[0,0], 'upper':[.5,2]},
     {'solution':[(.5,1e-8),(.5,1e-8)], 'converged':True}),
    ('binomial_probability', {'trials':10, 'successes':5, 'probability':.5},
     {'pmf':(252/1024,1e-12), 'cdf':(638/1024,1e-12), 'survival':(386/1024,1e-12)}),
    ('poisson_probability', {'rate':2, 'count':0},
     {'pmf':(math.exp(-2),1e-12), 'cdf':(math.exp(-2),1e-12),
      'survival':(-math.expm1(-2),1e-12)}),
    ('normal_mean_interval', {'values':[8,10,12,10], 'known_sigma':2},
     {'mean':(10,1e-12), 'standard_error':(1,1e-12),
      'lower':(8.040036015459947,1e-10), 'upper':(11.959963984540053,1e-10)}),
    ('adaptive_integral', {'coefficients':[0,0,1], 'lower':0, 'upper':1},
     {'integral':(1/3,1e-10), 'converged':True}),
    ('polynomial_minimize', {'coefficients':[1,-2,1], 'lower':-2, 'upper':2},
     {'x':(1,1e-7), 'value':(0,1e-12), 'converged':True}),
)


def reference_errors(actual, expected, path='result'):
    """Compare selected fields; reject nonfinite values, wrong types and shapes."""
    if isinstance(expected, tuple):
        target, tolerance = expected
        if (type(actual) not in (int,float) or not math.isfinite(actual)
                or abs(actual-target) > tolerance):
            return [path + ': numeric reference mismatch']
    elif isinstance(expected, dict):
        if not isinstance(actual, dict):
            return [path + ': expected object']
        return [error for key, value in expected.items()
                for error in (reference_errors(actual[key], value, path+'.'+key)
                              if key in actual else [path+'.'+key+': missing'])]
    elif isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return [path + ': array shape mismatch']
        return [error for i, (a,e) in enumerate(zip(actual,expected))
                for error in reference_errors(a,e,path+'['+str(i)+']')]
    elif type(actual) is not type(expected) or actual != expected:
        return [path + ': exact reference mismatch']
    return []


def audit_newton(operations, run_plan, verify_report):
    """Explicitly run the fixed fixtures, separately from regular Studio use."""
    names = [name for name, _, _ in REFERENCES]
    expected = {name for name, (module, _) in operations.items() if module == 'NEWTON'}
    inventory_errors = []
    if set(names) != expected or len(names) != len(set(names)):
        inventory_errors.append('NEWTON reference inventory mismatch')
    results = []
    for name, params, reference in REFERENCES:
        errors = []
        try:
            envelope = run_plan([{'id':'reference', 'operation':name,
                                  'parameters':copy.deepcopy(params)}])
            if not verify_report(envelope):
                errors.append('report integrity or structure failed')
            else:
                records = envelope['report']['results']
                if (len(records) != 1 or records[0].get('id') != 'reference'
                        or records[0].get('module') != 'NEWTON'
                        or records[0].get('status') != 'ok'):
                    errors.append('operation execution or routing failed')
                else:
                    errors.extend(reference_errors(records[0].get('result'), reference))
        except (ValueError, TypeError, ArithmeticError, KeyError, RuntimeError, OSError) as exc:
            errors.append('execution exception: ' + type(exc).__name__)
        results.append({'operation':name, 'passed':not errors, 'errors':errors})
    return {'schema':1, 'scope':'bounded_newton_analytic_references',
            'expected_operations':len(expected), 'reference_cases':len(results),
            'passed_cases':sum(r['passed'] for r in results),
            'inventory_errors':inventory_errors, 'results':results,
            'passed':not inventory_errors and all(r['passed'] for r in results),
            'industrial_certification':False}


def main():
    from omega_operations import OPERATIONS
    from omega_workbench import run_plan, verify_report
    report = audit_newton(OPERATIONS, run_plan, verify_report)
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

"""Typed numeric exchanges, legacy behavior and local HTTP integration."""
import tempfile
import unittest
from pathlib import Path
from omega_exchange import resolve_reference
from omega_workbench import run_plan, validate_plan, verify_report
from omega_atlas import analyze_plan
from test_omega_release import running


def block(id, operation, **parameters):
    return dict(id=id, operation=operation, parameters=parameters)


def ref(id, field, kind=None):
    value = {'$ref': id, 'field': field}
    if kind is not None:
        value['kind'] = kind
    return value


PLAN = [block('heat', 'heat_diffusion', initial=[0, 8, 0], ratio=.25, steps=1),
        block('stats', 'describe', values=ref('heat', 'temperature', 'vector')),
        block('mat', 'matrix_product', left=[[1, 2]], right=[[3], [4]]),
        block('mat2', 'matrix_product', left=ref('mat', 'values', 'matrix'), right=[[2]])]


class ExchangeTests(unittest.TestCase):
    def test_vector_matrix_and_analysis(self):
        report = run_plan(PLAN)
        self.assertTrue(verify_report(report))
        results = report['report']['results']
        self.assertTrue(all(r['status']=='ok' for r in results))
        self.assertAlmostEqual(results[1]['result']['mean'], 4/3)
        self.assertEqual(results[3]['result']['values'], [[22.]])
        self.assertEqual(analyze_plan(PLAN)['stages'], [['heat', 'mat'], ['stats', 'mat2']])

    def test_legacy_and_explicit_scalar(self):
        base = block('a', 'describe', values=[1,3])
        for kind in (None, 'scalar'):
            plan = [base, block('b', 'polynomial', coefficients=[1,2], x=ref('a','mean',kind))]
            self.assertEqual(run_plan(plan)['report']['results'][1]['result']['value'], 5)
        report = run_plan([PLAN[0], block('b', 'describe', values=ref('heat','temperature'))])
        self.assertEqual(report['report']['results'][1]['status'], 'error')

    def test_shapes_and_copy(self):
        data = {'a': {'x': [[1,2],[3,4]]}}
        transferred = resolve_reference(ref('a','x','matrix'), data)
        transferred[0][0] = 99
        self.assertEqual(data['a']['x'][0][0], 1)
        for value, kind in (([True], 'vector'), ([float('nan')], 'vector'), ([1]*129, 'vector'),
                            ([[1],[2,3]], 'matrix'), ([[1]*17], 'matrix'), ({'x':1}, 'vector'),
                            ([1e7], 'vector'), ([], 'vector'), (None, 'scalar')):
            with self.subTest(kind=kind, value=str(value)[:30]), self.assertRaises(ValueError):
                resolve_reference(ref('a','x',kind), {'a':{'x':value}})

    def test_invalid_and_unavailable_references(self):
        for value in (ref('later','temperature','vector'), ref('heat','temperature','object'),
                      dict(ref('heat','temperature','vector'), extra=True)):
            with self.assertRaises(ValueError): validate_plan([PLAN[0],block('b','describe',values=value)])
        for value in (ref('heat','missing','vector'), ref('heat','temperature','matrix')):
            p = [PLAN[0],block('b','describe',values=value),block('c','describe',values=[1])]
            self.assertEqual([r['status'] for r in run_plan(p)['report']['results']], ['ok','error','ok'])

    def test_http_queue_and_reports(self):
        with tempfile.TemporaryDirectory() as d, running(Path(d)/'db') as req:
            direct = req('/api/plan', PLAN)
            req('/api/jobs', PLAN)
            self.assertEqual(req('/api/jobs/run', {})['sha256'], direct['sha256'])
            self.assertEqual(req('/api/plans'), [direct, direct])
            self.assertEqual(req('/api/plan/analyze', PLAN)['dependency_depth'], 2)

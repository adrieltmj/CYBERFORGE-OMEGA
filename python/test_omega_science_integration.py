"""Regression coverage for the new scientific operations and plan routing."""
import tempfile
import unittest
from pathlib import Path

from omega_catalog import catalog
from omega_resources import PlanBudgetError, estimate_validated
from omega_workbench import run_plan, verify_report
from test_omega_release import running


QR = dict(id='fit', operation='least_squares',
          parameters={'matrix': [[1,0],[1,1],[1,2]], 'rhs': [2,5,8]})
INTERPOLATION = dict(id='curve', operation='linear_interpolate',
                     parameters={'x': [0,1,2], 'y': [0,2,4], 'points': [.5,1.5]})


class ScientificIntegrationTests(unittest.TestCase):
    def test_catalogue_and_budget(self):
        entries = {o['name']: m['id'] for m in catalog()['modules'] for o in m['operations']}
        self.assertEqual(entries['least_squares'], 'NEWTON')
        self.assertEqual(entries['linear_interpolate'], 'NEWTON')
        self.assertEqual(estimate_validated([QR, INTERPOLATION])['credits'], 11)
        with self.assertRaises(PlanBudgetError):
            run_plan([QR, INTERPOLATION], budget=10)

    def test_vector_exchange(self):
        predict = dict(id='prediction', operation='dot',
                       parameters={'left': {'$ref':'fit', 'field':'solution', 'kind':'vector'},
                                   'right': [1,3]})
        envelope = run_plan([QR, predict, INTERPOLATION])
        self.assertTrue(verify_report(envelope))
        fit, p, curve = envelope['report']['results']
        self.assertEqual([fit['status'], p['status'], curve['status']], ['ok']*3)
        self.assertAlmostEqual(fit['result']['solution'][0], 2)
        self.assertAlmostEqual(fit['result']['solution'][1], 3)
        self.assertAlmostEqual(p['result']['dot'], 11)
        self.assertEqual(curve['result']['predictions'], [1,3])
        self.assertAlmostEqual(curve['result']['integral'], 4)

    def test_sparse_cross_engine_chain(self):
        encode = dict(id='csr', operation='sparse_encode',
                      parameters={'matrix': [[0,3,0],[2,0,-1]]})
        multiply = dict(id='product', operation='sparse_matvec', parameters={
            'rows': {'$ref':'csr','field':'rows'},
            'cols': {'$ref':'csr','field':'cols'},
            'values': {'$ref':'csr','field':'values','kind':'vector'},
            'indices': {'$ref':'csr','field':'indices','kind':'vector'},
            'indptr': {'$ref':'csr','field':'indptr','kind':'vector'},
            'vector': [2,4,1]})
        total = dict(id='total', operation='dot', parameters={
            'left': {'$ref':'product','field':'values','kind':'vector'}, 'right': [1,1]})
        plan = [encode,multiply,total]
        self.assertEqual(estimate_validated(plan)['credits'],17)
        envelope = run_plan(plan,budget=17)
        self.assertTrue(verify_report(envelope))
        results = envelope['report']['results']
        self.assertEqual([r['status'] for r in results], ['ok']*3)
        self.assertEqual(results[1]['result']['values'], [12,3])
        self.assertEqual(results[2]['result']['dot'],15)

    def test_failure_isolation(self):
        bad = dict(id='bad', operation='least_squares',
                   parameters={'matrix': [[1,2],[2,4]], 'rhs': [1,2]})
        result = run_plan([bad, INTERPOLATION])['report']['results']
        self.assertEqual([r['status'] for r in result], ['error','ok'])

    def test_loopback_and_queue(self):
        with tempfile.TemporaryDirectory() as tmp, running(Path(tmp)/'db') as req:
            plan = [QR, INTERPOLATION]
            self.assertEqual(req('/api/plan/analyze', plan)['operation_count'], 2)
            self.assertEqual(req('/api/plan/resources', plan)['credits'], 11)
            self.assertTrue(verify_report(req('/api/plan', plan)))
            req('/api/jobs', plan)
            self.assertEqual(req('/api/jobs/run', {})['state'], 'completed')
            self.assertTrue(verify_report(req('/api/plans')[-1]))

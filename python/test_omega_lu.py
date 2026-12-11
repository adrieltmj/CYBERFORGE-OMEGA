import copy
import unittest
from unittest.mock import patch
from omega_lu import linear_system_many, _factor_lu
from omega_numerics import linear_system
from omega_workbench import run_plan, verify_report
from omega_catalog import catalog


class LUTests(unittest.TestCase):
    def test_repeated_solutions_with_late_pivot(self):
        a = [[1, 2, 0], [2, 4, 1], [0, 1, 1]]
        b = [[5, 13, 5], [2, 3, 0]]
        before = copy.deepcopy((a, b))
        result = linear_system_many(a, b)
        self.assertEqual(result['permutation'], [0, 2, 1])
        self.assertEqual(result['systems'], 2)
        for actual, expected in zip(result['solutions'], [[1, 2, 3], [0, 1, -1]]):
            for x, y in zip(actual, expected):
                self.assertAlmostEqual(x, y)
        self.assertTrue(all(d['backward_error'] <= 1e-14 for d in result['diagnostics']))
        self.assertEqual((a, b), before)

    def test_factorization_identity(self):
        a = [[0., 2., 1.], [3., 4., 1.], [1., 1., 2.]]
        lu, permutation = _factor_lu(a)
        for i in range(3):
            for j in range(3):
                value = sum((1. if i == k else lu[i][k] if i > k else 0.) *
                            (lu[k][j] if k <= j else 0.) for k in range(3))
                self.assertAlmostEqual(value, a[permutation[i]][j])

    def test_factor_once_and_maximum_order(self):
        a = [[2 if i == j else 0 for j in range(32)] for i in range(32)]
        b = [[i + k for i in range(32)] for k in range(8)]
        with patch('omega_lu._factor_lu', wraps=_factor_lu) as factor:
            result = linear_system_many(a, b)
            factor.assert_called_once()
        self.assertEqual(result['solutions'], [[v/2 for v in rhs] for rhs in b])
        self.assertTrue(all(d['residual_inf'] == 0 for d in result['diagnostics']))

    def test_legacy_single_solver_reference(self):
        a, b = [[0, 2], [3, 4]], [4, 11]
        result = linear_system_many(a, [b])
        self.assertEqual(result['solutions'][0], linear_system(a, b)['solution'])

    def test_invalid_and_singular(self):
        cases = [
            ([], [[1]]), ([[1, 2]], [[1]]), ([[1]], []),
            ([[1]], [[1]] * 9), ([[1]], [[1, 2]]),
            ([[True]], [[1]]), ([[1]], [[float('nan')]]),
            ([[1, 2], [2, 4]], [[1, 2]]),
            ([[1, 1], [1, 1 + 1e-14]], [[2, 2]]),
            ([[0]], [[0]]),
        ]
        for a, b in cases:
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                linear_system_many(a, b)

    def test_catalogue_and_report(self):
        example = next(op['example'] for module in catalog()['modules']
                       for op in module['operations'] if op['name'] == 'linear_system_many')
        envelope = run_plan([example])
        self.assertTrue(verify_report(envelope))
        record = envelope['report']['results'][0]
        self.assertEqual(record['module'], 'NEWTON')
        self.assertEqual(record['status'], 'ok')
        self.assertEqual(record['result']['solutions'], [[1, 2], [2, 1]])

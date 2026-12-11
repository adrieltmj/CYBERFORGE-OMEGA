"""Bounded scientific LU factorization and repeated real linear solves."""
import math
from omega_math_contract import linear_residual_diagnostics

MAX_ORDER = 32
MAX_SYSTEMS = 8
PIVOT_TOLERANCE = 1e-12


def _number(value):
    if type(value) not in (int, float) or not -1e6 <= value <= 1e6:
        raise ValueError('invalid numeric input')
    return float(value)


def _checked(value):
    if not math.isfinite(value):
        raise ValueError('nonfinite LU arithmetic')
    return value


def _factor_lu(a):
    """Packed L/U with row permutation; input is a validated square snapshot."""
    n = len(a)
    lu = [row[:] for row in a]
    scales = [max(map(abs, row)) for row in lu]
    permutation = list(range(n))
    if min(scales) == 0:
        raise ValueError('singular system')
    for k in range(n):
        pivot = max(range(k, n), key=lambda i: _checked(abs(lu[i][k]) / scales[i]))
        if abs(lu[pivot][k]) / scales[pivot] <= PIVOT_TOLERANCE:
            raise ValueError('singular or numerically small pivot')
        lu[k], lu[pivot] = lu[pivot], lu[k]
        scales[k], scales[pivot] = scales[pivot], scales[k]
        permutation[k], permutation[pivot] = permutation[pivot], permutation[k]
        for i in range(k + 1, n):
            factor = _checked(lu[i][k] / lu[k][k])
            lu[i][k] = factor
            for j in range(k + 1, n):
                lu[i][j] = _checked(lu[i][j] - _checked(factor * lu[k][j]))
    return lu, permutation


def _solve_factored(lu, permutation, rhs):
    n = len(lu)
    y = [0.0] * n
    for i in range(n):
        y[i] = _checked(math.fsum([rhs[permutation[i]], *(
            -_checked(lu[i][j] * y[j]) for j in range(i))]))
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        value = _checked(math.fsum([y[i], *(
            -_checked(lu[i][j] * x[j]) for j in range(i + 1, n))]))
        x[i] = _checked(value / lu[i][i])
    return x


def linear_system_many(matrix, right_sides):
    """Solve A*x=b for 1..8 RHS vectors using one scaled-pivot LU.

    Each right_sides entry is a vector, not a matrix column layout.
    No condition estimate or forward accuracy guarantee is implied.
    """
    if not isinstance(matrix, list) or not 1 <= len(matrix) <= MAX_ORDER:
        raise ValueError('invalid system order')
    n = len(matrix)
    if any(not isinstance(row, list) or len(row) != n for row in matrix):
        raise ValueError('expected square matrix')
    if not isinstance(right_sides, list) or not 1 <= len(right_sides) <= MAX_SYSTEMS:
        raise ValueError('invalid right-hand side count')
    if any(not isinstance(rhs, list) or len(rhs) != n for rhs in right_sides):
        raise ValueError('invalid right-hand side shape')
    a = [[_number(v) for v in row] for row in matrix]
    vectors = [[_number(v) for v in rhs] for rhs in right_sides]
    lu, permutation = _factor_lu(a)
    solutions = []
    diagnostics = []
    for rhs in vectors:
        x = _solve_factored(lu, permutation, rhs)
        solutions.append(x)
        diagnostics.append(linear_residual_diagnostics(a, rhs, x))
    return {'method': 'scaled_partial_pivot_lu', 'order': n,
            'systems': len(vectors), 'permutation': permutation,
            'solutions': solutions, 'diagnostics': diagnostics}

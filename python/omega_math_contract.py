"""Shared bounded residual diagnostics for built-in real linear solvers."""
import math

MAX_ROWS = 128
MAX_COLUMNS = 32


def _finite(value):
    if type(value) not in (float, int):
        raise ValueError('invalid diagnostic number')
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError('nonfinite diagnostic number') from exc
    if not math.isfinite(result):
        raise ValueError('nonfinite diagnostic number')
    return result


def residual_vector(matrix, rhs, solution):
    """Return A*x-b using accurate summation of Float64 products.

    Products are still rounded binary64 arithmetic. This is not an exact
    residual certificate, a convergence test or a forward-error bound.
    """
    if not isinstance(matrix, list) or not 1 <= len(matrix) <= MAX_ROWS:
        raise ValueError('invalid diagnostic row count')
    if not isinstance(solution, list) or not 1 <= len(solution) <= MAX_COLUMNS:
        raise ValueError('invalid diagnostic column count')
    if not isinstance(rhs, list) or len(rhs) != len(matrix):
        raise ValueError('invalid diagnostic right-hand side')
    if any(not isinstance(row, list) or len(row) != len(solution) for row in matrix):
        raise ValueError('invalid diagnostic matrix shape')
    x = [_finite(v) for v in solution]
    b = [_finite(v) for v in rhs]
    result = []
    for row, target in zip(matrix, b):
        products = [_finite(_finite(v) * w) for v, w in zip(row, x)]
        result.append(_finite(math.fsum([*products, -target])))
    return result


def linear_residual_diagnostics(matrix, rhs, solution):
    """Normwise infinity-norm backward error for a real linear system.

    A zero denominator implies the all-zero residual under this arithmetic;
    a nonfinite scale is rejected, never reported as zero error.
    """
    residual = max(map(abs, residual_vector(matrix, rhs, solution)))
    matrix_norm = max(math.fsum(abs(_finite(v)) for v in row) for row in matrix)
    solution_norm = max(abs(_finite(v)) for v in solution)
    rhs_norm = max(abs(_finite(v)) for v in rhs)
    scale = _finite(matrix_norm * solution_norm + rhs_norm)
    return {'residual_inf': residual,
            'backward_error': _finite(residual / scale) if scale else 0.0}

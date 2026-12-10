"""Bounded local scientific least squares using Householder QR."""
import math


def least_squares(matrix, rhs):
    """Fit a full-column-rank real matrix; return solution and residual diagnostics.

    Rank rejection uses a numerical threshold, not a condition number estimate.
    The input is not modified; no normal equations or external dependencies.
    """
    if not isinstance(matrix, list) or not 1 <= len(matrix) <= 128:
        raise ValueError('expected 1 to 128 rows')
    m = len(matrix)
    if not isinstance(matrix[0], list) or not 1 <= len(matrix[0]) <= min(m, 32):
        raise ValueError('expected 1 to 32 columns, not more than rows')
    n = len(matrix[0])
    if any(not isinstance(row, list) or len(row) != n for row in matrix):
        raise ValueError('ragged matrix')
    if not isinstance(rhs, list) or len(rhs) != m:
        raise ValueError('invalid right-hand side')
    def number(x):
        if type(x) not in (int, float) or not -1e6 <= x <= 1e6:
            raise ValueError('expected bounded finite number')
        return float(x)
    a = [[number(x) for x in row] for row in matrix]
    b = [number(x) for x in rhs]
    r = [row[:] for row in a]
    z = b[:]
    scale = max(math.hypot(*(row[j] for row in a)) for j in range(n))
    tol = 16 * math.ulp(1.0) * max(m, n) * scale
    if scale < 1e-150:
        raise ValueError('zero or unsupported tiny matrix scale')
    for k in range(n):
        v = [r[i][k] for i in range(k, m)]
        norm = math.hypot(*v)
        if norm <= tol:
            raise ValueError('numerically rank-deficient matrix')
        alpha = -math.copysign(norm, v[0])
        v[0] -= alpha
        vnorm = math.hypot(*v)
        v = [x / vnorm for x in v]
        for j in range(k + 1, n):
            factor = 2 * math.fsum(t * r[i][j] for i, t in enumerate(v, k))
            for i, t in enumerate(v, k):
                r[i][j] -= factor * t
        factor = 2 * math.fsum(t * z[i] for i, t in enumerate(v, k))
        for i, t in enumerate(v, k):
            z[i] -= factor * t
        r[k][k] = alpha
        for i in range(k + 1, m):
            r[i][k] = 0.0
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (z[i] - math.fsum(r[i][j] * x[j] for j in range(i + 1, n))) / r[i][i]
    residual = [math.fsum([*(u * v for u, v in zip(row, x)), -y]) for row, y in zip(a, b)]
    residual_norm = math.hypot(*residual)
    if not all(math.isfinite(v) for v in [*x, residual_norm]):
        raise ValueError('nonfinite solution')
    return {'solution': x, 'residual_l2': residual_norm,
            'rows': m, 'columns': n, 'method': 'householder_qr'}

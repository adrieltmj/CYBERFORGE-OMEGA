"""Bounded symmetric eigensolver for local scientific calculations."""
import math


def symmetric_eigen(matrix):
    """Cyclic Jacobi eigenpairs, ascending eigenvalues and column eigenvectors.

    Diagnostics are floating-point residuals, not certified error bounds.
    Only exactly symmetric real matrices are accepted.
    """
    if not isinstance(matrix, list) or not 1 <= len(matrix) <= 16:
        raise ValueError('expected 1 to 16 rows')
    n = len(matrix)
    if any(not isinstance(row, list) or len(row) != n for row in matrix):
        raise ValueError('expected square matrix')
    if any(type(x) not in (int, float) or not -1e6 <= x <= 1e6 for row in matrix for x in row):
        raise ValueError('expected bounded finite values')
    original = [[float(x) for x in row] for row in matrix]
    if any(original[i][j] != original[j][i] for i in range(n) for j in range(i)):
        raise ValueError('expected symmetric matrix')
    scale = max(abs(x) for row in original for x in row) or 1.0
    a = [[x / scale for x in row] for row in original]
    v = [[float(i == j) for j in range(n)] for i in range(n)]
    threshold = 8 * math.ulp(1.0) * n
    sweeps = 0
    for sweep in range(64):
        if max((abs(a[i][j]) for i in range(n) for j in range(i)), default=0.0) <= threshold:
            break
        for p in range(n-1):
            for q in range(p+1, n):
                off = a[p][q]
                if abs(off) <= threshold:
                    continue
                tau = (a[q][q] - a[p][p]) / (2 * off)
                t = math.copysign(1.0, tau) / (abs(tau) + math.hypot(1.0, tau))
                c = 1 / math.hypot(1.0, t)
                s = t * c
                a[p][p] -= t * off
                a[q][q] += t * off
                a[p][q] = a[q][p] = 0.0
                for k in range(n):
                    if k != p and k != q:
                        u, w = a[k][p], a[k][q]
                        a[k][p] = a[p][k] = c*u - s*w
                        a[k][q] = a[q][k] = s*u + c*w
                    u, w = v[k][p], v[k][q]
                    v[k][p], v[k][q] = c*u - s*w, s*u + c*w
        sweeps = sweep + 1
    if max((abs(a[i][j]) for i in range(n) for j in range(i)), default=0.0) > threshold:
        raise ValueError('eigensolver did not converge')
    order = sorted(range(n), key=lambda k: a[k][k])
    values = [a[k][k] * scale for k in order]
    vectors = [[row[k] for k in order] for row in v]
    normalized = [[x / scale for x in row] for row in original]
    residual = max(abs(math.fsum(normalized[i][k]*vectors[k][j] for k in range(n)) - (values[j]/scale)*vectors[i][j]) for i in range(n) for j in range(n))
    orthogonality = max(abs(math.fsum(vectors[k][i]*vectors[k][j] for k in range(n)) - float(i == j)) for i in range(n) for j in range(n))
    return {'eigenvalues': values, 'eigenvectors': vectors, 'scaled_residual_max': residual,
            'orthogonality_error_max': orthogonality, 'sweeps': sweeps,
            'method': 'cyclic_jacobi'}

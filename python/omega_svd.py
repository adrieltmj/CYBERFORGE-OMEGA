"""Bounded compact numerical SVD via one-sided Jacobi rotations."""
import math


def compact_svd(matrix):
    """Return retained singular triplets, not a complete null-space basis.

    Rank uses a relative floating-point threshold; diagnostics are not proofs.
    U has m rows and rank columns; Vt has rank rows and n columns.
    """
    if not isinstance(matrix, list) or not 1 <= len(matrix) <= 16:
        raise ValueError('expected 1 to 16 rows')
    m = len(matrix)
    if not isinstance(matrix[0], list) or not 1 <= len(matrix[0]) <= 16:
        raise ValueError('expected 1 to 16 columns')
    n = len(matrix[0])
    if any(not isinstance(row, list) or len(row) != n for row in matrix):
        raise ValueError('ragged matrix')
    if any(type(x) not in (int, float) or not -1e6 <= x <= 1e6 for row in matrix for x in row):
        raise ValueError('expected bounded finite values')
    scale = max(abs(x) for row in matrix for x in row) or 1.0
    if scale < 1e-150:
        raise ValueError('unsupported tiny matrix scale')
    original = [[float(x) / scale for x in row] for row in matrix]
    wide = m < n
    tall = list(map(list, zip(*original))) if wide else original
    cols = list(map(list, zip(*tall)))
    k = len(cols)
    right = [[float(i == j) for i in range(k)] for j in range(k)]
    eps = math.ulp(1.0)
    tol = 16 * eps * max(m, n)
    sweeps = 0
    for sweep in range(80):
        changed = False
        cutoff = tol * max(math.hypot(*c) for c in cols)
        for p in range(k):
            for q in range(p+1, k):
                a, b = cols[p], cols[q]
                na, nb = math.hypot(*a), math.hypot(*b)
                if min(na, nb) <= cutoff:
                    continue
                cross = math.fsum(x*y for x,y in zip(a,b))
                if abs(cross) <= tol * na * nb:
                    continue
                tau = (nb*nb-na*na)/(2*cross)
                t = math.copysign(1.0,tau)/(abs(tau)+math.hypot(1.0,tau))
                c = 1/math.hypot(1.0,t)
                s = t*c
                cols[p] = [c*x-s*y for x,y in zip(a,b)]
                cols[q] = [s*x+c*y for x,y in zip(a,b)]
                a,b = right[p],right[q]
                right[p] = [c*x-s*y for x,y in zip(a,b)]
                right[q] = [s*x+c*y for x,y in zip(a,b)]
                changed = True
        sweeps = sweep+1
        if not changed:
            break
    norms = [math.hypot(*col) for col in cols]
    cutoff = tol * max(norms)
    order = sorted((i for i in range(k) if norms[i] > cutoff), key=lambda i: -norms[i])
    left_cols = [[x/norms[i] for x in cols[i]] for i in order]
    right_cols = [right[i] for i in order]
    if wide:
        left_cols, right_cols = right_cols, left_cols
    rank = len(order)
    u = [[col[i] for col in left_cols] for i in range(m)]
    vt = right_cols
    def orth_error(vectors):
        return max((abs(math.fsum(x*y for x,y in zip(a,b))-float(i==j))
                    for i,a in enumerate(vectors) for j,b in enumerate(vectors)), default=0.0)
    orth = max(orth_error(left_cols),orth_error(right_cols))
    residual = max(abs(math.fsum(u[i][l]*norms[idx]*vt[l][j] for l,idx in enumerate(order))-original[i][j])
                   for i in range(m) for j in range(n))
    if orth > 4*tol or residual > 8*tol*max(1,k):
        raise ValueError('SVD did not meet numerical diagnostics')
    return {'u':u,'singular_values':[norms[i]*scale for i in order], 'vt':vt,
            'rank':rank,'rank_threshold':cutoff*scale,'scaled_residual_max':residual,
            'orthogonality_error_max':orth,'sweeps':sweeps,'method':'one_sided_jacobi'}

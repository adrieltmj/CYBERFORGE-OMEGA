"""Numerical Moore-Penrose inverse and condition diagnostics via compact SVD."""
import math
from omega_svd import compact_svd


def matrix_diagnostics(matrix):
    d = compact_svd(matrix)
    s = d['singular_values']
    full = d['rank'] == min(len(matrix), len(matrix[0]))
    return {'rank': d['rank'], 'full_rank': full, 'singular_values': s,
            'rank_threshold': d['rank_threshold'],
            'condition_2': s[0]/s[-1] if full else None,
            'retained_condition_2': s[0]/s[-1] if s else None}


def pseudo_inverse(matrix):
    """Return truncated numerical pseudoinverse, shape n by m."""
    d = compact_svd(matrix)
    u, s, vt = d['u'], d['singular_values'], d['vt']
    m, n = len(matrix), len(matrix[0])
    inverse = [[math.fsum((vt[k][i]/v)*u[j][k] for k,v in enumerate(s))
                for j in range(m)] for i in range(n)]
    if not all(math.isfinite(x) for row in inverse for x in row):
        raise ValueError('nonfinite inverse')
    return {'values': inverse, 'rank': d['rank'], 'rank_threshold': d['rank_threshold'],
            'method': 'truncated_svd'}

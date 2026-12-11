"""Bounded box-constrained strictly convex scientific quadratic optimization."""
import math
from fractions import Fraction

MAX_ORDER = 16
MAX_SWEEPS = 512


def _number(value):
    if type(value) not in (int, float) or not -1e6 <= value <= 1e6:
        raise ValueError('invalid quadratic input')
    return float(value)


def box_quadratic_minimize(matrix, rhs, lower, upper, tolerance=1e-8, max_sweeps=256):
    """Minimize 0.5*x^T A*x-b^T*x subject to componentwise finite bounds.

    Restricts A to symmetric positive strictly diagonally dominant matrices.
    Exact rational comparisons check this sufficient convexity condition for
    the validated binary64 inputs. Coordinate minimization uses binary64.
    Convergence denotes an absolute componentwise KKT residual tolerance,
    not a certified objective-gap bound.
    """
    if not isinstance(matrix, list) or not 1 <= len(matrix) <= MAX_ORDER:
        raise ValueError('invalid matrix order')
    n = len(matrix)
    if any(not isinstance(row, list) or len(row) != n for row in matrix):
        raise ValueError('expected square matrix')
    if any(not isinstance(v, list) or len(v) != n for v in (rhs, lower, upper)):
        raise ValueError('invalid vector shape')
    if type(tolerance) not in (int, float) or not 1e-12 <= tolerance <= 1e-2:
        raise ValueError('invalid KKT tolerance')
    if type(max_sweeps) is not int or not 1 <= max_sweeps <= MAX_SWEEPS:
        raise ValueError('invalid sweep budget')
    a = [[_number(v) for v in row] for row in matrix]
    b, lo, hi = (list(map(_number, v)) for v in (rhs, lower, upper))
    if any(l > h for l, h in zip(lo, hi)):
        raise ValueError('invalid box bounds')
    if any(a[i][j] != a[j][i] for i in range(n) for j in range(i)):
        raise ValueError('matrix must be symmetric')
    for i, row in enumerate(a):
        diag = Fraction(row[i])
        off = sum((abs(Fraction(v)) for j,v in enumerate(row) if i != j), Fraction(0))
        if diag < Fraction(1, 10**12) or diag <= off:
            raise ValueError('matrix must have positive strictly dominant diagonal')
    x = [min(h, max(l, 0.0)) for l,h in zip(lo,hi)]

    def gradient():
        return [math.fsum([*(v*w for v,w in zip(row,x)), -b[i]])
                for i,row in enumerate(a)]

    def kkt(g):
        violations = []
        for v,l,h,gi in zip(x,lo,hi,g):
            if l == h:
                violation = 0.0
            elif v == l:
                violation = max(0.0, -gi)
            elif v == h:
                violation = max(0.0, gi)
            else:
                violation = abs(gi)
            violations.append(violation)
        return max(violations)

    initial_gradient = gradient()
    initial_kkt = kkt(initial_gradient)
    current = initial_kkt
    sweeps = 0
    while current > tolerance and sweeps < max_sweeps:
        for i,row in enumerate(a):
            if lo[i] == hi[i]:
                continue
            off = math.fsum([b[i], *(-row[j]*x[j] for j in range(n) if j != i)])
            x[i] = min(hi[i], max(lo[i], off/row[i]))
        sweeps += 1
        current = kkt(gradient())
    g = gradient()
    objective = math.fsum(0.5*v*(gi-bi) for v,gi,bi in zip(x,g,b))
    if not all(math.isfinite(v) for v in [*x,*g,current,objective]):
        raise ValueError('nonfinite optimization result')
    return {'method':'cyclic_coordinate_minimization','solution':x,
            'objective':objective,'gradient':g,'sweeps':sweeps,
            'initial_kkt_residual_inf':initial_kkt,'kkt_residual_inf':current,
            'tolerance':float(tolerance),'converged':current<=tolerance,
            'reason':'kkt_tolerance' if current<=tolerance else 'sweep_limit',
            'active_lower':[i for i in range(n) if lo[i]!=hi[i] and x[i]==lo[i]],
            'active_upper':[i for i in range(n) if lo[i]!=hi[i] and x[i]==hi[i]],
            'fixed_coordinates':[i for i in range(n) if lo[i]==hi[i]],
            'objective_gap_certified':False}

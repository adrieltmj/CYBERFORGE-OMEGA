"""Bounded natural cubic spline interpolation of local scientific data."""
from bisect import bisect_right
from math import fsum, isfinite

MAX_SAMPLES = 128
MAX_POINTS = 256


def _vector(values, minimum, maximum):
    if not isinstance(values, list) or not minimum <= len(values) <= maximum:
        raise ValueError('invalid spline vector size')
    if any(type(v) not in (int, float) or not -1e6 <= v <= 1e6 for v in values):
        raise ValueError('invalid spline number')
    return list(map(float, values))


def natural_cubic_spline(x, y, points):
    """Natural boundary spline; no extrapolation or accuracy certificate."""
    x = _vector(x, 2, MAX_SAMPLES)
    y = _vector(y, 2, MAX_SAMPLES)
    points = _vector(points, 1, MAX_POINTS)
    n = len(x)
    if len(y) != n:
        raise ValueError('sample shape mismatch')
    h = [b-a for a, b in zip(x, x[1:])]
    span = x[-1]-x[0]
    if any(step < 1e-9*max(1.0, span) for step in h):
        raise ValueError('unordered or insufficiently separated samples')
    if any(not x[0] <= p <= x[-1] for p in points):
        raise ValueError('extrapolation is not supported')

    # Thomas elimination for strictly diagonally dominant tridiagonal system.
    slopes = [(y[i+1]-y[i])/h[i] for i in range(n-1)]
    diag = [2*(h[i-1]+h[i]) for i in range(1, n-1)]
    rhs = [6*(slopes[i]-slopes[i-1]) for i in range(1, n-1)]
    for i in range(1, n-2):
        factor = h[i]/diag[i-1]
        diag[i] -= factor*h[i]
        rhs[i] -= factor*rhs[i-1]
    second = [0.0]*n
    for i in range(n-3, -1, -1):
        second[i+1] = (rhs[i]-h[i+1]*second[i+2])/diag[i]

    predictions, derivatives = [], []
    for p in points:
        i = min(bisect_right(x, p)-1, n-2)
        step = h[i]
        t = (p-x[i])/step
        u = 1-t
        m0, m1 = second[i:i+2]
        predictions.append(fsum([u*y[i], t*y[i+1],
                                 step**2*((u**3-u)*m0+(t**3-t)*m1)/6]))
        derivatives.append(fsum([slopes[i],
                                 step*((1-3*u*u)*m0+(3*t*t-1)*m1)/6]))
    integral = fsum(step*(y[i]+y[i+1])/2 -
                    step**3*(second[i]+second[i+1])/24
                    for i, step in enumerate(h))
    if not all(isfinite(v) for v in [*predictions, *derivatives, *second, integral]):
        raise ValueError('nonfinite spline result')
    return {'points': points, 'predictions': predictions,
            'derivatives': derivatives, 'knot_second_derivatives': second,
            'integral': integral, 'domain': [x[0], x[-1]],
            'sample_count': n, 'boundary': 'natural'}

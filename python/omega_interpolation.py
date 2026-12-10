"""Bounded piecewise-linear interpolation for local scientific datasets."""
from bisect import bisect_right
from math import fsum


def _numbers(values, name, minimum, maximum):
    if not isinstance(values, (list, tuple)) or not minimum <= len(values) <= maximum:
        raise ValueError(f'{name}: expected {minimum} to {maximum} values')
    result = []
    for value in values:
        if type(value) not in (int, float) or not -1e6 <= value <= 1e6:
            raise ValueError(f'{name}: expected finite numbers within +/-1e6')
        result.append(float(value))
    return result


def linear_interpolate(x, y, points):
    """Interpolate within the sampled domain, without extrapolation.

    Returns predictions and trapezoidal integral of the piecewise-linear curve.
    The integral is exact for the interpolant, not necessarily the original function.
    """
    x = _numbers(x, 'x', 2, 128)
    y = _numbers(y, 'y', 2, 128)
    points = _numbers(points, 'points', 1, 256)
    if len(x) != len(y):
        raise ValueError('x and y must have the same length')
    if any(b <= a for a, b in zip(x, x[1:])):
        raise ValueError('x must be strictly increasing')
    if any(not x[0] <= p <= x[-1] for p in points):
        raise ValueError('extrapolation is not supported')
    predictions = []
    for p in points:
        i = min(bisect_right(x, p) - 1, len(x) - 2)
        t = (p - x[i]) / (x[i+1] - x[i])
        predictions.append((1-t)*y[i] + t*y[i+1])
    area = fsum((b-a)*(u+v)/2 for a,b,u,v in zip(x,x[1:],y,y[1:]))
    return {'points': points, 'predictions': predictions, 'integral': area,
            'domain': [x[0], x[-1]], 'sample_count': len(x)}

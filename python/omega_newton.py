"""Bounded polynomial calculus; coefficients in ascending power order."""
import math
from omega_primitives import number, vector


def _coefficients(coefficients):
    a = vector(coefficients)
    if len(a) > 24:
        raise ValueError('polynomial degree budget exceeded')
    return a


def _evaluate(a, x):
    y = d = dd = 0.0
    for c in reversed(a):
        dd = dd*x + 2*d
        d = d*x + y
        y = y*x + c
    return y, d, dd


def polynomial_derivatives(coefficients, x):
    """Evaluate a polynomial and its first two derivatives using Horner."""
    y, d, dd = _evaluate(_coefficients(coefficients), number(x, 10))
    return dict(value=y, derivative=d, second_derivative=dd)


def polynomial_integral(coefficients, lower, upper, intervals=64):
    """Composite Simpson with refinement; error estimate is not a bound."""
    a = _coefficients(coefficients)
    lo, hi = number(lower, 10), number(upper, 10)
    if type(intervals) is not int or not 2 <= intervals <= 512 or intervals % 2:
        raise ValueError('even interval count required (2–512)')
    def simpson(n):
        h = (hi-lo)/n
        return h/3 * math.fsum((1 if i in (0,n) else 4 if i%2 else 2)
                               * _evaluate(a, lo+i*h)[0] for i in range(n+1))
    coarse, fine = simpson(intervals), simpson(2*intervals)
    return dict(integral=fine, coarse_integral=coarse,
                estimated_error=abs(fine-coarse)/15, intervals=2*intervals,
                method='composite_simpson')


def polynomial_root(coefficients, lower, upper, tolerance=1e-8, max_iterations=128):
    """Safeguarded Newton within a sign-changing bracket, with bisection fallback."""
    a = _coefficients(coefficients)
    lo, hi = number(lower, 10), number(upper, 10)
    tol = number(tolerance, 1)
    if not lo < hi or not 1e-12 <= tol <= .1 or type(max_iterations) is not int or not 1 <= max_iterations <= 128:
        raise ValueError('invalid root solver configuration')
    fl, fh = _evaluate(a, lo)[0], _evaluate(a, hi)[0]
    def result(x, iterations, converged, reason, newton_steps):
        return dict(root=x, residual=abs(_evaluate(a,x)[0]), bracket=[lo,hi],
                    bracket_half_width=(hi-lo)/2, iterations=iterations,
                    converged=converged, reason=reason, newton_steps=newton_steps)
    if fl == 0 or fh == 0:
        x = lo if fl == 0 else hi
        lo = hi = x
        return result(x, 0, True, 'computed_zero', 0)
    if (fl < 0) == (fh < 0):
        raise ValueError('root requires a sign-changing bracket')
    newton_steps = 0
    for i in range(1, max_iterations+1):
        mid = lo + (hi-lo)/2
        if (hi-lo)/2 <= tol:
            return result(mid, i-1, True, 'bracket_tolerance', newton_steps)
        fm, dm, _ = _evaluate(a, mid)
        x = mid
        if dm != 0:
            candidate = mid - fm/dm
            margin = (hi-lo)/4
            if lo+margin <= candidate <= hi-margin:
                x = candidate
                newton_steps += 1
        fx = _evaluate(a,x)[0]
        if fx == 0:
            lo = hi = x
            return result(x, i, True, 'computed_zero', newton_steps)
        if (fl < 0) == (fx < 0):
            lo, fl = x, fx
        else:
            hi = x
    return result(lo+(hi-lo)/2, max_iterations, (hi-lo)/2 <= tol,
                  'bracket_tolerance' if (hi-lo)/2 <= tol else 'iteration_limit', newton_steps)

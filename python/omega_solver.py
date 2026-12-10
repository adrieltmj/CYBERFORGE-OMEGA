"""Bounded adaptive quadrature and interval minimization of polynomials."""
import math
from fractions import Fraction


def _number(x, limit):
    if type(x) not in (int, float) or not -limit <= x <= limit:
        raise ValueError('invalid number')
    return float(x)


def _setup(coefficients, lower, upper, tolerance):
    if not isinstance(coefficients, list) or not 1 <= len(coefficients) <= 16:
        raise ValueError('invalid polynomial')
    a = [_number(x, 1e6) for x in coefficients]
    lo, hi = _number(lower, 2), _number(upper, 2)
    tol = _number(tolerance, 1)
    if not lo < hi or not 1e-12 <= tol <= .1:
        raise ValueError('invalid interval or tolerance')
    def evaluate(x):
        y = 0.0
        for c in reversed(a):
            y = y*x+c
        return y
    return evaluate, lo, hi, tol


def adaptive_integral(coefficients, lower, upper, tolerance=1e-8, max_panels=256):
    """Refine Simpson panels; confirm convergence against an exact rational polynomial integral."""
    f, lo, hi, tol = _setup(coefficients, lower, upper, tolerance)
    if type(max_panels) is not int or max_panels not in (4, 8, 16, 32, 64, 128, 256, 512, 1024):
        raise ValueError('invalid panel budget')
    # Input bounds are already checked. Treat the supplied binary64 values as
    # exact rationals for an independent antiderivative reference.
    lq, hq = Fraction(lo), Fraction(hi)
    reference = sum((Fraction(float(c)) * (hq**i-lq**i)/i
                     for i,c in enumerate(coefficients,1)), Fraction(0))
    tolerance_q = Fraction(tol)
    def simpson(n):
        h = (hi-lo)/n
        return h/3 * math.fsum((1 if i in (0,n) else 4 if i%2 else 2)*f(lo+i*h) for i in range(n+1))
    n = 2
    coarse = simpson(n)
    evaluations = 3
    while n < max_panels:
        n *= 2
        fine = simpson(n)
        evaluations += n+1
        error = abs(fine-coarse)/15
        reference_error = abs(Fraction(fine)-reference)
        if error <= tol and reference_error <= tolerance_q:
            return {'integral':fine, 'estimated_error':error, 'reference_abs_error':float(reference_error), 'panels':n, 'evaluations':evaluations,
                    'converged':True, 'reason':'estimated_tolerance'}
        coarse = fine
    return {'integral':fine, 'estimated_error':error, 'reference_abs_error':float(reference_error), 'panels':n, 'evaluations':evaluations,
            'converged':False, 'reason':'panel_limit'}


def polynomial_minimize(coefficients, lower, upper, tolerance=1e-8, max_iterations=128):
    """Golden-section search; interval must be unimodal for a global minimum claim."""
    f, lo, hi, tol = _setup(coefficients, lower, upper, tolerance)
    if type(max_iterations) is not int or not 1 <= max_iterations <= 128:
        raise ValueError('invalid iteration budget')
    endpoints = [(lo,f(lo)), (hi,f(hi))]
    ratio = (math.sqrt(5)-1)/2
    c, d = hi-ratio*(hi-lo), lo+ratio*(hi-lo)
    fc, fd = f(c), f(d)
    iterations = 0
    while hi-lo > tol and iterations < max_iterations:
        if fc <= fd:
            hi, d, fd = d, c, fc
            c = hi-ratio*(hi-lo)
            fc = f(c)
        else:
            lo, c, fc = c, d, fd
            d = lo+ratio*(hi-lo)
            fd = f(d)
        iterations += 1
    mid = lo+(hi-lo)/2
    x, value = min([*endpoints,(mid,f(mid)),(c,fc),(d,fd)], key=lambda p:(p[1],p[0]))
    return {'x':x,'value':value,'search_interval':[lo,hi],'iterations':iterations,
            'converged':hi-lo <= tol,'global_minimum_certified':False,
            'reason':'interval_tolerance' if hi-lo <= tol else 'iteration_limit'}

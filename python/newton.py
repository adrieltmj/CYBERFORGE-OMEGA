"""Bounded exact polynomial algebra and numerical one-dimensional methods."""
from fractions import Fraction
import math
import re

MAX_COEFFICIENTS = 33
TOKEN = re.compile(r"[+-]?[0-9]+(?:/[0-9]+|\.[0-9]+)?\Z")


def rational(value):
    if type(value) is int:
        if value.bit_length() > 200:
            raise ValueError("integer exceeds input budget")
        value = str(value)
    if not isinstance(value, str) or len(value) > 64 or not TOKEN.fullmatch(value):
        raise ValueError("expected a bounded integer, decimal or fraction")
    try:
        return Fraction(value)
    except ZeroDivisionError as exc:
        raise ValueError("zero denominator") from exc


def polynomial(coefficients):
    if not isinstance(coefficients, (list, tuple)) or not 1 <= len(coefficients) <= MAX_COEFFICIENTS:
        raise ValueError("expected 1 to 33 coefficients")
    values = [rational(c) for c in coefficients]
    while len(values) > 1 and values[-1] == 0:
        values.pop()
    return values


def exact_evaluate(coefficients, x):
    result = Fraction(0)
    point = rational(x)
    for coefficient in reversed(polynomial(coefficients)):
        result = result * point + coefficient
        if max(result.numerator.bit_length(), result.denominator.bit_length()) > 8192:
            raise ValueError("exact result exceeds arithmetic budget")
    return str(result)


def differentiate(coefficients):
    c = polynomial(coefficients)
    return [str(i * c[i]) for i in range(1, len(c))] or ["0"]


def antiderivative(coefficients):
    return ["0"] + [str(c / i) for i, c in enumerate(polynomial(coefficients), 1)]


def numerical_problem(coefficients, lower, upper, tolerance, max_steps):
    if any(type(v) not in (int, float) or not -1e6 <= v <= 1e6 for v in (lower, upper)) or lower >= upper:
        raise ValueError("invalid interval")
    if type(tolerance) not in (int, float) or not 1e-12 <= tolerance <= 1:
        raise ValueError("invalid tolerance")
    if type(max_steps) is not int or not 1 <= max_steps <= 256:
        raise ValueError("invalid iteration budget")
    c = [float(v) for v in polynomial(coefficients)]
    def evaluate(x):
        y = 0.0
        for v in reversed(c):
            y = y * x + v
        if not math.isfinite(y):
            raise ValueError("nonfinite numerical result")
        return y
    return evaluate, float(lower), float(upper)


def bisect_root(coefficients, lower, upper, tolerance=1e-9, max_steps=128):
    f, a, b = numerical_problem(coefficients, lower, upper, tolerance, max_steps)
    fa, fb = f(a), f(b)
    if fa == 0:
        return dict(root=a, residual=0.0, iterations=0, converged=True)
    if fb == 0:
        return dict(root=b, residual=0.0, iterations=0, converged=True)
    if (fa > 0) == (fb > 0):
        raise ValueError("interval does not bracket a sign change")
    for step in range(1, max_steps + 1):
        mid = a + (b - a) / 2
        fm = f(mid)
        if fm == 0 or (b - a) / 2 <= tolerance:
            return dict(root=mid, residual=abs(fm), iterations=step, converged=True)
        if mid in (a, b):
            return dict(root=mid, residual=abs(fm), iterations=step, converged=False)
        if (fa > 0) == (fm > 0):
            a, fa = mid, fm
        else:
            b = mid
    mid = a + (b - a) / 2
    return dict(root=mid, residual=abs(f(mid)), iterations=max_steps, converged=(b-a)/2 <= tolerance)


def minimize_unimodal(coefficients, lower, upper, tolerance=1e-9, max_steps=128):
    """Golden-section search; caller must ensure unimodality on the interval."""
    f, a, b = numerical_problem(coefficients, lower, upper, tolerance, max_steps)
    original = (a, b)
    ratio = (math.sqrt(5) - 1) / 2
    c, d = b-ratio*(b-a), a+ratio*(b-a)
    fc, fd = f(c), f(d)
    steps = 0
    while b-a > tolerance and steps < max_steps and a < c < d < b:
        if fc <= fd:
            b, d, fd = d, c, fc
            c = b-ratio*(b-a)
            fc = f(c)
        else:
            a, c, fc = c, d, fd
            d = a+ratio*(b-a)
            fd = f(d)
        steps += 1
    x = min((*original, a, b, a+(b-a)/2), key=f)
    return dict(x=x, value=f(x), iterations=steps, converged=b-a <= tolerance)

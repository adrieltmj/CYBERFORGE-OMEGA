"""Bounded educational simulations with analytic reference solutions."""
import math
import random


def _number(x, lo, hi):
    if type(x) not in (int, float) or not lo <= x <= hi:
        raise ValueError('invalid simulation value')
    return float(x)


def _integer(x, lo, hi):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError('invalid simulation count')
    return x


def logistic_growth(initial, rate=1, dt=.1, steps=100, sample_every=10):
    """RK4 for normalized population growth p'=rate*p*(1-p), 0<=p<=1."""
    p0 = _number(initial, 0, 1)
    rate = _number(rate, 0, 10)
    h = _number(dt, 1e-6, 1)
    steps = _integer(steps, 1, 4096)
    stride = _integer(sample_every, 1, 4096)
    if rate*h > .25 or (steps+stride-1)//stride+1 > 128:
        raise ValueError('step or sample budget exceeded')
    def reference(t):
        if p0 == 0 or p0 == 1 or rate == 0:
            return p0
        return p0/(p0+(1-p0)*math.exp(-rate*t))
    def f(p):
        return rate*p*(1-p)
    p = p0
    times, values, exact = [0.0], [p], [p0]
    for i in range(1, steps+1):
        k1 = f(p)
        k2 = f(p+h*k1/2)
        k3 = f(p+h*k2/2)
        k4 = f(p+h*k3)
        p += h*(k1+2*k2+2*k3+k4)/6
        if not 0 <= p <= 1:
            raise ValueError('solution outside physical bounds')
        if i % stride == 0 or i == steps:
            t = i*h
            times.append(t)
            values.append(p)
            exact.append(reference(t))
    return {'method':'rk4', 'times':times, 'values':values, 'reference':exact,
            'max_sampled_abs_error':max(abs(a-b) for a,b in zip(values,exact))}


def monte_carlo_integral(coefficients, samples=4096, seed=74):
    """Estimate polynomial integral on [0,1] using seeded uniform samples."""
    if not isinstance(coefficients, list) or not 1 <= len(coefficients) <= 16:
        raise ValueError('invalid polynomial degree')
    c = [_number(x, -1e6, 1e6) for x in coefficients]
    n = _integer(samples, 2, 16384)
    seed = _integer(seed, 0, 2**32-1)
    rng = random.Random(seed)
    mean, m2 = 0., 0.
    for i in range(1, n+1):
        u = rng.random()
        value = 0.
        for a in reversed(c):
            value = value*u+a
        delta = value-mean
        mean += delta/i
        m2 += delta*(value-mean)
    exact = math.fsum(a/(i+1) for i,a in enumerate(c))
    return {'method':'uniform-monte-carlo', 'samples':n, 'seed':seed,
            'estimate':mean, 'standard_error':math.sqrt(max(0.,m2/(n-1))/n),
            'reference':exact, 'absolute_error':abs(mean-exact)}

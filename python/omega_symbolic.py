"""Bounded exact univariate polynomial algebra over Q[x]."""
from fractions import Fraction

MAX_COEFFICIENTS = 16
MAX_RATIONAL_BITS = 512


def _trim(p):
    while len(p)>1 and p[-1]==0:
        p.pop()
    return p


def _bounded(v):
    if max(v.numerator.bit_length(),v.denominator.bit_length())>MAX_RATIONAL_BITS:
        raise ValueError('rational coefficient budget exceeded')
    return v


def _polynomial(values):
    if not isinstance(values,list) or not 1<=len(values)<=MAX_COEFFICIENTS:
        raise ValueError('invalid polynomial degree budget')
    if any(type(v) is not int or abs(v)>1_000_000 for v in values):
        raise ValueError('expected bounded integer coefficients')
    return _trim([_bounded(Fraction(v)) for v in values])


def _degree(p):
    return -1 if p==[0] else len(p)-1


def _encode(p):
    return [str(_bounded(v)) for v in _trim(p[:])]


def polynomial_symbolic(coefficients):
    """Ascending coefficients; exact derivative and primitive with zero constant."""
    p = _polynomial(coefficients)
    d = [_bounded(i*v) for i,v in enumerate(p) if i] or [Fraction(0)]
    integral = [Fraction(0)] + [_bounded(v/(i+1)) for i,v in enumerate(p)]
    return {'domain':'Q[x]','degree':_degree(p),'coefficients':_encode(p),
            'derivative':_encode(d),'antiderivative':_encode(integral),
            'integration_constant':'0'}


def polynomial_division(dividend, divisor):
    """Exact Euclidean division of bounded coefficient arrays."""
    a,b = _polynomial(dividend),_polynomial(divisor)
    if _degree(b)<0:
        raise ValueError('zero polynomial divisor')
    r = a[:]
    q = [Fraction(0)]*max(1,len(a)-len(b)+1)
    steps = 0
    while _degree(r)>=_degree(b):
        if steps>=MAX_COEFFICIENTS:
            raise ValueError('division step budget exceeded')
        shift = len(r)-len(b)
        factor = _bounded(r[-1]/b[-1])
        q[shift] = factor
        for i,v in enumerate(b):
            r[shift+i] = _bounded(r[shift+i]-_bounded(factor*v))
        _trim(r)
        steps += 1
    _trim(q)
    return {'domain':'Q[x]','quotient':_encode(q),'remainder':_encode(r),
            'quotient_degree':_degree(q),'remainder_degree':_degree(r),'steps':steps}

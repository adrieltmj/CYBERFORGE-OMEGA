"""Bounded exact rational calculus and certified decimal-grid enclosures."""
from fractions import Fraction
from math import isqrt
from omega_precision import _rational,_bounded

def _coefficients(values):
    if not isinstance(values,list) or not 1<=len(values)<=24:
        raise ValueError('invalid coefficient count')
    return [_rational(v) for v in values]

def _eval(coefficients,x):
    out=Fraction(0)
    for v in reversed(coefficients):
        out=_bounded(_bounded(out*x)+v)
    return out

def rational_definite_integral(coefficients,lower,upper):
    """Exact polynomial integral; ascending power coefficient convention."""
    a=_coefficients(coefficients)
    lo,hi=_rational(lower),_rational(upper)
    anti=[Fraction(0)]+[_bounded(c/(i+1)) for i,c in enumerate(a)]
    value=_bounded(_eval(anti,hi)-_eval(anti,lo))
    return dict(integral=str(value),exact=True,method='rational_antiderivative')

def rational_root_bracket(coefficients,lower,upper,tolerance='1/1000000',max_iterations=128):
    """Exact sign evaluations, bisection enclosure, not a uniqueness proof."""
    a=_coefficients(coefficients)
    lo,hi,tol=map(_rational,(lower,upper,tolerance))
    if not lo<hi or tol<=0 or type(max_iterations) is not int or not 1<=max_iterations<=256:
        raise ValueError('invalid rational bracket configuration')
    fl,fh=_eval(a,lo),_eval(a,hi)
    if not any(a): raise ValueError('zero polynomial has no isolated bracket')
    if fl==0: hi=lo
    elif fh==0: lo=hi
    elif (fl<0)==(fh<0): raise ValueError('sign-changing bracket required')
    iterations=0
    while hi-lo>tol and iterations<max_iterations:
        mid=_bounded((lo+hi)/2)
        fm=_eval(a,mid)
        iterations+=1
        if fm==0:
            lo=hi=mid
        elif (fl<0)==(fm<0):
            lo,fl=mid,fm
        else:
            hi=mid
    width=_bounded(hi-lo)
    return dict(lower=str(lo),upper=str(hi),width=str(width),iterations=iterations,
                converged=width<=tol,exact_root=width==0,
                method='exact_rational_bisection',uniqueness_proven=False)

def certified_sqrt(value,decimal_places=32):
    """Prove containment on a fixed decimal grid using integer inequalities."""
    q=_rational(value)
    if q<0 or type(decimal_places) is not int or not 1<=decimal_places<=256:
        raise ValueError('invalid square root enclosure configuration')
    scale=10**decimal_places
    scaled=q.numerator*scale*scale
    base=isqrt(scaled//q.denominator)
    exact=base*base*q.denominator==scaled
    upper=base if exact else base+1
    return dict(lower=str(Fraction(base,scale)),upper=str(Fraction(upper,scale)),
                width=str(Fraction(upper-base,scale)),decimal_places=decimal_places,
                exact=exact,method='integer_square_root_grid')

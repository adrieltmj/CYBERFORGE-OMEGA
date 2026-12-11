"""Exact rational Horner evaluation followed by bounded decimal rounding."""
import re
from decimal import Context, Decimal, Inexact, ROUND_HALF_EVEN, localcontext
from fractions import Fraction

MAX_RATIONAL_BITS = 4096
_DECIMAL = re.compile(r'[+-]?[0-9]{1,8}(?:\.[0-9]{1,56})?')


def _bounded(v):
    if max(v.numerator.bit_length(),v.denominator.bit_length())>MAX_RATIONAL_BITS:
        raise ValueError('exact rational budget exceeded')
    return v


def _input(value, limit):
    if not isinstance(value,str) or len(value)>66 or not _DECIMAL.fullmatch(value):
        raise ValueError('expected bounded fixed-point decimal string')
    rational = Fraction(value)
    if abs(rational)>limit:
        raise ValueError('decimal magnitude exceeded')
    return _bounded(rational)


def _round(value, precision):
    context = Context(prec=precision,rounding=ROUND_HALF_EVEN,Emin=-4096,Emax=4096,traps=[])
    with localcontext(context) as ctx:
        ctx.clear_flags()
        result = Decimal(value.numerator)/Decimal(value.denominator)
        if not result.is_finite():
            raise ValueError('nonfinite decimal result')
        return str(result),bool(ctx.flags[Inexact])


def decimal_polynomial(coefficients, x, precision=64):
    """Exact polynomial value and derivative, rounded once per result."""
    if type(precision) is not int or not 16<=precision<=128:
        raise ValueError('invalid decimal precision')
    if not isinstance(coefficients,list) or not 1<=len(coefficients)<=16:
        raise ValueError('invalid polynomial degree budget')
    a = [_input(v,1_000_000) for v in coefficients]
    point = _input(x,10)
    y = d = Fraction(0)
    for c in reversed(a):
        d = _bounded(_bounded(d*point)+y)
        y = _bounded(_bounded(y*point)+c)
    value,vi = _round(y,precision)
    derivative,di = _round(d,precision)
    return {'value':value,'derivative':derivative,'precision':precision,
            'rounding':'half_even','method':'exact_rational_horner',
            'value_inexact':vi,'derivative_inexact':di}

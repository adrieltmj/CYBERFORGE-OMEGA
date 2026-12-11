"""Exact rational and controlled decimal arithmetic, without code evaluation."""
from fractions import Fraction
from decimal import Decimal, localcontext, ROUND_HALF_EVEN, DecimalException
import re

MAX_TERMS=65
MAX_BITS=4096
MAX_DIGITS=128


def _bounded(q):
    if max(q.numerator.bit_length(),q.denominator.bit_length())>MAX_BITS:
        raise ValueError('rational bit budget exceeded')
    return q


def _rational(v):
    if type(v) is int and abs(v)<=10**MAX_DIGITS:
        return _bounded(Fraction(v))
    if isinstance(v,str) and len(v)<=260 and re.fullmatch(r'[+-]?[0-9]{1,128}(?:/[1-9][0-9]{0,127}|\.[0-9]{1,128})?',v):
        return _bounded(Fraction(v))
    raise ValueError('expected bounded integer or rational string')


def _poly(values):
    if not isinstance(values,list) or not 1<=len(values)<=MAX_TERMS:
        raise ValueError('invalid coefficient count')
    a=[_rational(v) for v in values]
    while len(a)>1 and not a[-1]: a.pop()
    return a


def _trim(a):
    while len(a)>1 and not a[-1]: a.pop()
    return a or [Fraction(0)]


def _expression(a):
    terms=[]
    for power,c in reversed(list(enumerate(a))):
        if not c: continue
        coeff=abs(c)
        body=str(coeff) if power==0 else ('' if coeff==1 else str(coeff)+'*')+('x' if power==1 else 'x^'+str(power))
        terms.append(('-' if c<0 else '+',body))
    if not terms: return '0'
    sign,body=terms[0]
    return ('-' if sign=='-' else '')+body+''.join(' '+s+' '+b for s,b in terms[1:])


def _poly_result(a):
    a=_trim(a)
    coeffs=[str(_bounded(c)) for c in a]
    expression=_expression(a)
    if sum(map(len,coeffs))+len(expression)>24000:
        raise ValueError('symbolic result budget exceeded')
    return dict(coefficients=coeffs,degree=len(a)-1 if any(a) else None,expression=expression,exact=True)


def rational_polynomial(left,action,right=None,order=1):
    """Exact polynomial add, multiply, derivative or zero-constant antiderivative."""
    a=_poly(left)
    if action in ('add','multiply'):
        b=_poly(right)
        if action=='add':
            c=[_bounded((a[i] if i<len(a) else 0)+(b[i] if i<len(b) else 0)) for i in range(max(len(a),len(b)))]
        else:
            if len(a)+len(b)-1>MAX_TERMS: raise ValueError('polynomial degree budget exceeded')
            c=[Fraction(0)]*(len(a)+len(b)-1)
            for i,x in enumerate(a):
                for j,y in enumerate(b): c[i+j]=_bounded(c[i+j]+_bounded(x*y))
    elif action in ('derivative','integral'):
        if right is not None or type(order) is not int or not 1<=order<=8:
            raise ValueError('invalid calculus parameters')
        c=a[:]
        for _ in range(order):
            if action=='derivative':
                c=[_bounded(i*x) for i,x in enumerate(c) if i] or [Fraction(0)]
            else:
                if len(c)>=MAX_TERMS: raise ValueError('polynomial degree budget exceeded')
                c=[Fraction(0)]+[_bounded(x/(i+1)) for i,x in enumerate(c)]
    else: raise ValueError('unsupported symbolic operation')
    return _poly_result(c)


def rational_interpolate(points):
    """Create the exact interpolating polynomial using Newton divided differences."""
    if not isinstance(points,list) or not 1<=len(points)<=16 or any(not isinstance(p,list) or len(p)!=2 for p in points):
        raise ValueError('invalid interpolation points')
    x=[_rational(p[0]) for p in points];d=[_rational(p[1]) for p in points]
    if len(set(x))!=len(x): raise ValueError('duplicate interpolation abscissa')
    n=len(x)
    for j in range(1,n):
        for i in range(n-1,j-1,-1): d[i]=_bounded(_bounded(d[i]-d[i-1])/_bounded(x[i]-x[i-j]))
    a=[d[-1]]
    for i in range(n-2,-1,-1):
        c=[Fraction(0)]*(len(a)+1)
        for j,v in enumerate(a):
            c[j]=_bounded(c[j]-_bounded(v*x[i]));c[j+1]=_bounded(c[j+1]+v)
        c[0]=_bounded(c[0]+d[i]);a=c
    for point,expected in zip(x,points):
        actual=Fraction(0)
        for c in reversed(a): actual=_bounded(_bounded(actual*point)+c)
        if actual!=_rational(expected[1]): raise ValueError('interpolation verification failed')
    out=_poly_result(a);out['points_verified']=n
    return out


def rational_linear_system(matrix,rhs):
    """Exact Gaussian elimination with rational pivots and residual verification."""
    if not isinstance(rhs,list) or not 1<=len(rhs)<=12:
        raise ValueError('invalid system dimension')
    n=len(rhs)
    if not isinstance(matrix,list) or len(matrix)!=n or any(not isinstance(r,list) or len(r)!=n for r in matrix):
        raise ValueError('expected square matrix')
    a=[[_rational(v) for v in r] for r in matrix];b=[_rational(v) for v in rhs]
    rows=[r[:]+[v] for r,v in zip(a,b)]
    for j in range(n):
        pivot=max(range(j,n),key=lambda i:abs(rows[i][j]))
        if not rows[pivot][j]: raise ValueError('singular system')
        rows[j],rows[pivot]=rows[pivot],rows[j]
        for i in range(j+1,n):
            factor=_bounded(rows[i][j]/rows[j][j]);rows[i][j]=Fraction(0)
            for k in range(j+1,n+1): rows[i][k]=_bounded(rows[i][k]-_bounded(factor*rows[j][k]))
    x=[Fraction(0)]*n
    for i in range(n-1,-1,-1):
        v=rows[i][-1]
        for j in range(i+1,n): v=_bounded(v-_bounded(rows[i][j]*x[j]))
        x[i]=_bounded(v/rows[i][i])
    for row,target in zip(a,b):
        residual=-target
        for v,w in zip(row,x): residual=_bounded(residual+_bounded(v*w))
        if residual: raise ValueError('exact residual check failed')
    solution=[str(v) for v in x]
    if sum(map(len,solution))>24000: raise ValueError('exact solution budget exceeded')
    return dict(solution=solution,residual='0',exact=True,dimension=n,method='rational_gaussian')


def decimal_sqrt(value,precision=80):
    """Correctly rounded decimal square root, with explicit significant digits."""
    if type(precision) is not int or not 16<=precision<=256:
        raise ValueError('precision must be 16–256 digits')
    if type(value) is int and 0<=value<=10**MAX_DIGITS: value=str(value)
    if not isinstance(value,str) or len(value)>260 or not re.fullmatch(r'[0-9]{1,128}(?:\.[0-9]{1,128})?',value):
        raise ValueError('expected nonnegative decimal string')
    try:
        x=Decimal(value)
        with localcontext() as ctx:
            ctx.prec=precision;ctx.rounding=ROUND_HALF_EVEN
            root=x.sqrt()
        with localcontext() as ctx:
            ctx.prec=2*precision+MAX_DIGITS+8
            residual=abs(root*root-x)
        return dict(value=str(root),precision_digits=precision,absolute_squared_residual=str(residual),
                    rounding='half_even',method='decimal_sqrt',exact=residual.is_zero())
    except DecimalException as exc:
        raise ValueError('decimal calculation failed') from exc

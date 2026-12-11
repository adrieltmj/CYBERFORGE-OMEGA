"""Bounded scientific compute extensions; no external services or dependencies."""
import json
import math
import os
import subprocess
from omega_bridge import native_path
from omega_cpu_policy import cpu_capacity


def _number(v):
    if type(v) not in (int,float) or not -1e6<=v<=1e6:
        raise ValueError('invalid numeric value')
    return float(v)


def _vector(v,maximum):
    if not isinstance(v,list) or not 1<=len(v)<=maximum:
        raise ValueError('invalid vector length')
    return [_number(x) for x in v]


def _matrix(v,rows,cols):
    if not isinstance(v,list) or not 1<=len(v)<=rows:
        raise ValueError('invalid matrix height')
    a=[_vector(r,cols) for r in v]
    if any(len(r)!=len(a[0]) for r in a):
        raise ValueError('ragged matrix')
    return a


def _check_finite(values):
    if not all(math.isfinite(v) for v in values):
        raise ValueError('nonfinite numeric result')


def _reference_product(a,b):
    columns=list(zip(*b))
    return [[math.fsum(x*y for x,y in zip(row,col)) for col in columns] for row in a]


def _verify_projected(a,b,values):
    """Deterministic numerical screening, not a proof of matrix equality.

    Three fixed signed projections and corner spot checks. An adversarial
    or coincident error can evade them. Full verification remains default.
    """
    r,k,c=len(a),len(a[0]),len(b[0])
    row_bounds=[math.fsum(abs(x) for x in row) for row in b]
    scale=[math.fsum(abs(x)*y for x,y in zip(row,row_bounds)) for row in a]
    for pattern in range(3):
        signs=[1. if pattern==0 or (j%2==0 if pattern==1 else ((j*2654435761) & 0x80000000)==0) else -1. for j in range(c)]
        bx=[math.fsum(v*w for v,w in zip(row,signs)) for row in b]
        for i,row in enumerate(a):
            expected=math.fsum(v*w for v,w in zip(row,bx))
            actual=math.fsum(values[i*c+j]*signs[j] for j in range(c))
            if not math.isfinite(actual) or abs(actual-expected)>2e-12*max(1.,scale[i]):
                raise ValueError('native projection mismatch')
    for i,j in {(0,0),(r-1,c-1),(0,c-1),(r-1,0),(r//2,c//2)}:
        terms=[a[i][t]*b[t][j] for t in range(k)]
        expected=math.fsum(terms)
        if abs(values[i*c+j]-expected)>1e-12*max(1.,math.fsum(map(abs,terms))):
            raise ValueError('native sample mismatch')


def matrix_product_parallel(left,right,workers=4,backend='auto',verification='full'):
    """Full verification by default; projected screening is explicit opt-in."""
    a,b=_matrix(left,128,128),_matrix(right,128,128)
    r,k,c=len(a),len(a[0]),len(b[0])
    if k!=len(b) or r*k+k*c>2048 or r*c>1024:
        raise ValueError('matrix input or result budget exceeded')
    if type(workers) is not int or not 1<=workers<=8 or backend not in ('auto','rust','python') or verification not in ('full','projected'):
        raise ValueError('invalid backend, worker count or verification policy')
    path=native_path()
    if backend=='python' or (backend=='auto' and (not path.is_file() or not os.access(path,os.X_OK))):
        return dict(values=_reference_product(a,b),backend='python',workers_requested=workers,verification='compensated_sum')
    if not path.is_file() or not os.access(path,os.X_OK):
        raise ValueError('native executable unavailable')
    effective_workers=min(workers,cpu_capacity()['effective_cpus'],r)
    raw=' '.join(repr(x) for matrix in (a,b) for row in matrix for x in row)
    try:
        proc=subprocess.run([str(path),'matmul-stdin',str(r),str(k),str(c),str(effective_workers)],input=raw,
                            capture_output=True,text=True,encoding='utf-8',check=True,timeout=10)
        result=json.loads(proc.stdout)
        values=result['values']
        if result['rows']!=r or result['cols']!=c or not isinstance(values,list) or len(values)!=r*c:
            raise ValueError('native shape mismatch')
        if any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>k*1e12 for v in values):
            raise ValueError('invalid native result')
        if verification=='projected':
            _verify_projected(a,b,values)
        else:
            columns=list(zip(*b))
            reference=_reference_product(a,b)
            for i,row in enumerate(a):
                for j,col in enumerate(columns):
                    if abs(values[i*c+j]-reference[i][j])>1e-12*max(1.,math.fsum(abs(x*y) for x,y in zip(row,col))):
                        raise ValueError('native result mismatch')
    except (OSError,subprocess.SubprocessError,ValueError,TypeError,KeyError,ArithmeticError) as exc:
        raise ValueError('native matrix computation failed') from exc
    return dict(values=[values[i*c:(i+1)*c] for i in range(r)],backend='rust',workers_requested=workers,
                verification='full_python_crosscheck' if verification=='full' else 'deterministic_projection_screen')

def least_squares_qr(matrix,rhs):
    """Householder QR, overdetermined full-rank systems, without normal equations."""
    a=_matrix(matrix,128,32); b=_vector(rhs,128)
    m,n=len(a),len(a[0])
    if m<n or len(b)!=m or m*n>2048:
        raise ValueError('least squares dimensions or budget')
    r=[row[:] for row in a]; y=b[:]
    scale=max(math.hypot(*(r[i][j] for i in range(m))) for j in range(n))
    if scale==0: raise ValueError('rank deficient matrix')
    for j in range(n):
        v=[r[i][j] for i in range(j,m)]
        norm=math.hypot(*v)
        if norm<=1e-12*scale: raise ValueError('rank deficient or small pivot')
        alpha=-math.copysign(norm,v[0])
        v[0]-=alpha; length=math.hypot(*v)
        v=[x/length for x in v]
        for k in range(j,n):
            factor=2*math.fsum(v[i-j]*r[i][k] for i in range(j,m))
            for i in range(j,m): r[i][k]-=factor*v[i-j]
        factor=2*math.fsum(v[i-j]*y[i] for i in range(j,m))
        for i in range(j,m): y[i]-=factor*v[i-j]
        r[j][j]=alpha
        for i in range(j+1,m): r[i][j]=0.
    x=[0.]*n
    for i in range(n-1,-1,-1):
        x[i]=(y[i]-math.fsum(r[i][j]*x[j] for j in range(i+1,n)))/r[i][i]
    residual=[math.fsum([*(v*w for v,w in zip(row,x)),-target]) for row,target in zip(a,b)]
    norm=math.hypot(*residual)
    normal=math.hypot(*(math.fsum(a[i][j]*residual[i] for i in range(m)) for j in range(n)))
    _check_finite([*x,norm,normal])
    return dict(solution=x,residual_l2=norm,normal_residual_l2=normal,rank=n,method='householder_qr')


def tridiagonal_solve(lower,diagonal,upper,rhs):
    """Thomas algorithm on strictly row-diagonally dominant real systems."""
    d,b=_vector(diagonal,1024),_vector(rhs,1024)
    n=len(d)
    if n<2 or len(b)!=n: raise ValueError('invalid system size')
    a,c=_vector(lower,1023),_vector(upper,1023)
    if len(a)!=n-1 or len(c)!=n-1: raise ValueError('invalid band dimensions')
    for i in range(n):
        off=(abs(a[i-1]) if i else 0.)+(abs(c[i]) if i<n-1 else 0.)
        if abs(d[i])<=off or abs(d[i])<1e-12:
            raise ValueError('strict diagonal dominance required')
    p=d[:]; y=b[:]
    for i in range(1,n):
        factor=a[i-1]/p[i-1]
        p[i]-=factor*c[i-1];y[i]-=factor*y[i-1]
        if abs(p[i])<1e-12: raise ValueError('small pivot')
    x=[0.]*n;x[-1]=y[-1]/p[-1]
    for i in range(n-2,-1,-1): x[i]=(y[i]-c[i]*x[i+1])/p[i]
    residual=max(abs(math.fsum([d[i]*x[i],a[i-1]*x[i-1] if i else 0.,c[i]*x[i+1] if i<n-1 else 0.,-b[i]])) for i in range(n))
    norm=max(abs(d[i])+(abs(a[i-1]) if i else 0.)+(abs(c[i]) if i<n-1 else 0.) for i in range(n))*max(map(abs,x))+max(map(abs,b))
    _check_finite([*x,residual,norm])
    return dict(solution=x,residual_inf=residual,backward_error=residual/norm if norm else 0.,method='tridiagonal_thomas')

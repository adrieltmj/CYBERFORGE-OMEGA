"""Sparse scientific algebra without dense matrix allocation.

CSR indices are zero-based, sorted and unique within each row. The
iterative solver accepts a conservative, verifiable SPD subset.
"""
import math
from omega_high_compute import _vector, _check_finite

MAX_ROWS=2048
MAX_NNZ=8192
MAX_ITERATIONS=256
MAX_WORK=2_000_000


def _csr(row_ptr,indices,values,columns):
    if type(columns) is not int or not 1<=columns<=MAX_ROWS:
        raise ValueError('invalid column count')
    if not isinstance(row_ptr,list) or not 2<=len(row_ptr)<=MAX_ROWS+1 or any(type(v) is not int for v in row_ptr):
        raise ValueError('invalid CSR row pointers')
    if not isinstance(indices,list) or len(indices)>MAX_NNZ or any(type(v) is not int or not 0<=v<columns for v in indices):
        raise ValueError('invalid CSR column indices')
    if not isinstance(values,list) or len(values)!=len(indices):
        raise ValueError('invalid CSR values')
    data=_vector(values,MAX_NNZ) if values else []
    n=len(data)
    if row_ptr[0]!=0 or row_ptr[-1]!=n or any(a>b or a<0 or b>n for a,b in zip(row_ptr,row_ptr[1:])):
        raise ValueError('invalid CSR offsets')
    for a,b in zip(row_ptr,row_ptr[1:]):
        if any(indices[j]>=indices[j+1] for j in range(a,b-1)):
            raise ValueError('CSR columns must be strictly sorted')
    return tuple(row_ptr),tuple(indices),tuple(data)


def _multiply(csr,x):
    ptr,col,val=csr
    y=[math.fsum(val[j]*x[col[j]] for j in range(a,b)) for a,b in zip(ptr,ptr[1:])]
    _check_finite(y)
    return y


def sparse_matvec(row_ptr,indices,values,vector):
    """Compute A*x in O(nnz + rows), including empty rows."""
    x=_vector(vector,MAX_ROWS)
    csr=_csr(row_ptr,indices,values,len(x))
    return dict(values=_multiply(csr,x),rows=len(csr[0])-1,columns=len(x),nnz=len(csr[2]),method='csr_matvec')


def _dot(a,b):
    v=math.fsum(x*y for x,y in zip(a,b))
    if not math.isfinite(v): raise ValueError('nonfinite inner product')
    return v


def sparse_cg(row_ptr,indices,values,rhs,tolerance=1e-8,max_iterations=128):
    """Jacobi PCG with explicit true residual check and bounded iteration work.

    Require exact symmetry and positive strict row diagonal dominance:
    sufficient for SPD, but intentionally rejects other valid SPD matrices.
    """
    b=_vector(rhs,MAX_ROWS); n=len(b)
    csr=_csr(row_ptr,indices,values,n)
    ptr,col,val=csr
    if len(ptr)!=n+1 or type(max_iterations) is not int or not 1<=max_iterations<=MAX_ITERATIONS:
        raise ValueError('invalid square system or iteration limit')
    if type(tolerance) not in (int,float) or not 1e-12<=tolerance<=.1:
        raise ValueError('invalid tolerance')
    if max_iterations*(2*len(val)+8*n)>MAX_WORK:
        raise ValueError('iteration work budget exceeded')
    entries={(i,col[j]):val[j] for i in range(n) for j in range(ptr[i],ptr[i+1])}
    d=[]
    for i in range(n):
        pivot=entries.get((i,i),0.)
        off=math.fsum(abs(val[j]) for j in range(ptr[i],ptr[i+1]) if col[j]!=i)
        if pivot<=off or pivot<1e-12:
            raise ValueError('positive strict diagonal dominance required')
        d.append(pivot)
    if any(v!=entries.get((j,i),0.) for (i,j),v in entries.items()):
        raise ValueError('exact symmetry required')
    x=[0.]*n;r=b[:];norm_b=math.hypot(*b)
    target=tolerance*norm_b
    history=[norm_b]
    def result(iterations,reason):
        true_r=[bi-ai for bi,ai in zip(b,_multiply(csr,x))]
        residual=math.hypot(*true_r)
        relative=residual/norm_b if norm_b else residual
        _check_finite([*x,residual,relative])
        return dict(solution=x,iterations=iterations,residual_l2=residual,
                    relative_residual=relative,converged=residual<=target,
                    reason='residual_tolerance' if residual<=target else reason,
                    residual_history=history,nnz=len(val),method='jacobi_pcg')
    if norm_b==0: return result(0,'zero_rhs')
    z=[ri/di for ri,di in zip(r,d)];p=z[:];rho=_dot(r,z)
    for step in range(1,max_iterations+1):
        ap=_multiply(csr,p);den=_dot(p,ap)
        if den<=0 or rho<=0: return result(step-1,'numerical_breakdown')
        alpha=rho/den
        x=[xi+alpha*pi for xi,pi in zip(x,p)]
        # Recompute the true residual to avoid false convergence from drift.
        r=[bi-ai for bi,ai in zip(b,_multiply(csr,x))]
        residual=math.hypot(*r)
        _check_finite([*x,residual]);history.append(residual)
        if residual<=target: return result(step,'residual_tolerance')
        z=[ri/di for ri,di in zip(r,d)];next_rho=_dot(r,z)
        if next_rho<=0: return result(step,'numerical_breakdown')
        beta=next_rho/rho;p=[zi+beta*pi for zi,pi in zip(z,p)];rho=next_rho
        _check_finite(p)
    return result(max_iterations,'iteration_limit')

"""Bounded conjugate-gradient minimization of a strictly convex quadratic."""
import math
from omega_spectral import symmetric_eigen


def quadratic_minimize(matrix, rhs, tolerance=1e-10, max_iterations=128):
    """Minimize 0.5*x^T A*x-b^T*x for symmetric positive definite A."""
    spectral = symmetric_eigen(matrix)
    n = len(matrix)
    eig = spectral['eigenvalues']
    if eig[-1] < 1e-100 or eig[0] <= 1e-10*eig[-1]:
        raise ValueError('matrix must be numerically positive definite')
    if not isinstance(rhs, list) or len(rhs) != n or any(type(x) not in (int,float) or not -1e6 <= x <= 1e6 for x in rhs):
        raise ValueError('invalid rhs')
    if type(tolerance) not in (int,float) or not 1e-12 <= tolerance <= 1e-3:
        raise ValueError('invalid tolerance')
    if type(max_iterations) is not int or not 1 <= max_iterations <= 128:
        raise ValueError('invalid iteration budget')
    scale = eig[-1]
    a = [[v/scale for v in row] for row in matrix]
    b = [float(v)/scale for v in rhs]
    def dot(x,y): return math.fsum(u*v for u,v in zip(x,y))
    def mv(x): return [dot(row,x) for row in a]
    x = [0.0]*n
    r = b[:]
    p = r[:]
    # Normalize the search by the RHS norm to avoid tiny squared residuals.
    magnitude = math.hypot(*b)
    if magnitude:
        b = [v/magnitude for v in b]
        r = b[:]
        p = r[:]
    rr = dot(r,r)
    iterations = 0
    for _ in range(max_iterations):
        if math.sqrt(rr) <= tolerance:
            break
        ap = mv(p)
        denom = dot(p,ap)
        if denom <= 0 or not math.isfinite(denom):
            raise ValueError('invalid curvature')
        alpha = rr/denom
        x = [u+alpha*v for u,v in zip(x,p)]
        iterations += 1
        new_r = [u-v for u,v in zip(b,mv(x))]
        new_rr = dot(new_r,new_r)
        if math.sqrt(new_rr) <= tolerance:
            r, rr = new_r, new_rr
            break
        beta = new_rr/rr
        p = [u+beta*v for u,v in zip(new_r,p)]
        r, rr = new_r, new_rr
    solution = [v*magnitude for v in x]
    # Evaluate objective using the original inputs.
    objective = math.fsum(.5*solution[i]*dot(row,solution)-rhs[i]*solution[i]
                          for i,row in enumerate(matrix))
    residual = math.sqrt(rr)
    if not all(math.isfinite(v) for v in [*solution, objective, residual]):
        raise ValueError('nonfinite optimization result')
    return {'solution':solution, 'objective':objective, 'relative_residual':residual,
            'iterations':iterations, 'converged':residual <= tolerance,
            'method':'conjugate_gradient'}

"""Small, bounded numerical solvers with explicit residual diagnostics."""
import math


def _number(value):
    if type(value) not in (int, float) or not -1e6 <= value <= 1e6:
        raise ValueError('invalid numeric input')
    return float(value)


def linear_system(matrix, rhs):
    """Scaled partial-pivot elimination and normwise backward error, not a condition estimate."""
    if not isinstance(rhs, list) or not 1 <= len(rhs) <= 32:
        raise ValueError('invalid system size')
    n = len(rhs)
    if not isinstance(matrix, list) or len(matrix) != n or any(not isinstance(r, list) or len(r) != n for r in matrix):
        raise ValueError('expected square matrix')
    a = [[_number(v) for v in r] for r in matrix]
    b = [_number(v) for v in rhs]
    scales = [max(map(abs, r)) for r in a]
    if min(scales) == 0:
        raise ValueError('singular system')
    rows = [r[:] + [v] for r, v in zip(a, b)]
    for j in range(n):
        p = max(range(j, n), key=lambda i: abs(rows[i][j])/scales[i])
        if abs(rows[p][j])/scales[p] <= 1e-12:
            raise ValueError('singular or numerically small pivot')
        rows[j], rows[p] = rows[p], rows[j]
        scales[j], scales[p] = scales[p], scales[j]
        for i in range(j+1, n):
            factor = rows[i][j]/rows[j][j]
            rows[i][j] = 0.
            for k in range(j+1, n+1):
                rows[i][k] -= factor*rows[j][k]
    x = [0.]*n
    for i in range(n-1, -1, -1):
        x[i] = (rows[i][-1]-math.fsum(rows[i][j]*x[j] for j in range(i+1,n)))/rows[i][i]
    residual = max(abs(math.fsum([*(v*w for v,w in zip(r,x)), -y])) for r,y in zip(a,b))
    norm = max(math.fsum(map(abs,r)) for r in a)*max(map(abs,x))+max(map(abs,b))
    if not all(math.isfinite(v) for v in [*x,residual,norm]):
        raise ValueError('nonfinite solution')
    return {'solution':x, 'residual_inf':residual, 'backward_error':residual/norm if norm else 0.}


def damped_oscillator(mass, stiffness, damping, position, velocity, dt, steps, sample_every=None):
    return _damped_oscillator(mass,stiffness,damping,position,velocity,dt,steps,sample_every)


def _damped_oscillator(mass, stiffness, damping, position, velocity, dt, steps, sample_every=None, *, progress=None):
    """RK4 for a damped linear oscillator in SI units, with a conservative step budget."""
    m,k,c,x,v,h = map(_number,(mass,stiffness,damping,position,velocity,dt))
    if min(m,k,h)<=0 or c<0 or type(steps) is not int or not 1<=steps<=4096:
        raise ValueError('invalid oscillator configuration')
    w2, gamma = k/m, c/m
    if not math.isfinite(w2+gamma) or max(w2,gamma)>1e8 or h*(math.sqrt(w2)+gamma)>.1:
        raise ValueError('step or coefficient budget exceeded')
    def energy(a,b): return .5*(k*a*a+m*b*b)
    def accel(a,b): return -w2*a-gamma*b
    initial=energy(x,v)
    if sample_every is not None and (type(sample_every) is not int or not 1<=sample_every<=steps or (steps+sample_every-1)//sample_every>256):
        raise ValueError('invalid trajectory sampling budget')
    trajectory = [[0.,x,v]] if sample_every is not None else None
    if progress is not None: progress(0,steps,[x,v])
    for step in range(1,steps+1):
        a,b=v,accel(x,v)
        d,e=v+h*b/2,accel(x+h*a/2,v+h*b/2)
        f,g=v+h*e/2,accel(x+h*d/2,v+h*e/2)
        i,j=v+h*g,accel(x+h*f,v+h*g)
        x+=h*(a+2*d+2*f+i)/6
        v+=h*(b+2*e+2*g+j)/6
        if progress is not None and (step%((steps+15)//16)==0 or step==steps): progress(step,steps,[x,v])
        if trajectory is not None and (step%sample_every==0 or step==steps):
            trajectory.append([step*h,x,v])
    final=energy(x,v)
    if not all(math.isfinite(z) for z in (x,v,initial,final)):
        raise ValueError('nonfinite simulation')
    result = {'time_s':h*steps,'position_m':x,'velocity_m_s':v,'initial_energy_j':initial,'final_energy_j':final}
    if trajectory is not None: result['trajectory'] = trajectory
    return result

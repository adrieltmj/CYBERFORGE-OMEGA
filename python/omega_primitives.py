"""Small bounded reference operations, independent of orchestration."""
import math
import statistics
from prometheus_tensor import TensorTape
from prometheus_math import binary_metrics


def number(x, limit=1e6):
    if type(x) not in (int, float) or not -limit <= x <= limit:
        raise ValueError('invalid numeric input')
    return float(x)


def vector(xs):
    if not isinstance(xs, list) or not 1 <= len(xs) <= 128:
        raise ValueError('invalid vector length')
    return [number(x) for x in xs]


def describe(values):
    x = vector(values)
    return {'count': len(x), 'mean': statistics.mean(x), 'variance': statistics.pvariance(x)}


def dot(left, right):
    a, b = vector(left), vector(right)
    if len(a) != len(b):
        raise ValueError('incompatible vectors')
    return {'dot': math.fsum(x*y for x, y in zip(a, b))}


def polynomial(coefficients, x):
    a, x = vector(coefficients), number(x, 10)
    if len(a) > 32:
        raise ValueError('polynomial degree budget exceeded')
    t = TensorTape(); p = t.variable((1,), [x]); y = t.variable((1,), [0])
    for c in reversed(a):
        y = t.add(t.multiply(y, p), t.variable((1,), [c]))
    return {'value': t.value(y).values[0], 'derivative': t.backward(y)[p].values[0]}


def oscillator(mass, stiffness, position, velocity, dt, steps):
    return _oscillator(mass,stiffness,position,velocity,dt,steps)


def _oscillator(mass, stiffness, position, velocity, dt, steps, *, progress=None):
    """RK4 for a linear, undamped oscillator; SI units, bounded step size."""
    m,k,x,v,h = map(number, (mass, stiffness, position, velocity, dt))
    if m <= 0 or k <= 0 or h <= 0 or type(steps) is not int or not 1 <= steps <= 4096:
        raise ValueError('invalid oscillator configuration')
    w2 = k/m
    if not math.isfinite(w2) or w2 > 1e8 or h*math.sqrt(w2) > .2:
        raise ValueError('step too large for reference solver')
    def energy(a,b): return .5*(k*a*a+m*b*b)
    initial = energy(x,v)
    if progress is not None: progress(0,steps,[x,v])
    for step in range(1,steps+1):
        a,b = v,-w2*x
        c,d = v+h*b/2,-w2*(x+h*a/2)
        e,f = v+h*d/2,-w2*(x+h*c/2)
        g,i = v+h*f,-w2*(x+h*e)
        x += h*(a+2*c+2*e+g)/6
        v += h*(b+2*d+2*f+i)/6
        if progress is not None and (step%((steps+15)//16)==0 or step==steps): progress(step,steps,[x,v])
    final = energy(x,v)
    return {'time_s': h*steps, 'position_m': x, 'velocity_m_s': v,
            'initial_energy_j': initial, 'final_energy_j': final,
            'relative_energy_drift': abs(final-initial)/initial if initial else 0.}


def metrics(labels, probabilities):
    if not isinstance(labels,list) or len(labels)>128:
        raise ValueError('invalid labels')
    return binary_metrics(labels, vector(probabilities))

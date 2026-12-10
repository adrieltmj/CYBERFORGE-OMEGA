"""Bounded local scientific workbench: typed operations and reproducible reports."""
import hashlib
import json
import math
import statistics
from prometheus_tensor import TensorTape
from prometheus_math import binary_metrics
from omega_matrix import matrix_product
from omega_numerics import linear_system, damped_oscillator
from prometheus_resume import linear_fit
from omega_science_plus import exact_polynomial, heat_diffusion, bootstrap_mean, evaluate_linear, batch_statistics

from omega_deep_eval import dense_evaluate
from omega_cosmos import heat_grid, wave_line

VERSION = '0.47.0'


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
    """RK4 for a linear, undamped oscillator; SI units, bounded step size."""
    m,k,x,v,h = map(number, (mass, stiffness, position, velocity, dt))
    if m <= 0 or k <= 0 or h <= 0 or type(steps) is not int or not 1 <= steps <= 4096:
        raise ValueError('invalid oscillator configuration')
    w2 = k/m
    if not math.isfinite(w2) or w2 > 1e8 or h*math.sqrt(w2) > .2:
        raise ValueError('step too large for reference solver')
    def energy(a,b): return .5*(k*a*a+m*b*b)
    initial = energy(x,v)
    for _ in range(steps):
        a,b = v,-w2*x
        c,d = v+h*b/2,-w2*(x+h*a/2)
        e,f = v+h*d/2,-w2*(x+h*c/2)
        g,i = v+h*f,-w2*(x+h*e)
        x += h*(a+2*c+2*e+g)/6
        v += h*(b+2*d+2*f+i)/6
    final = energy(x,v)
    return {'time_s': h*steps, 'position_m': x, 'velocity_m_s': v,
            'initial_energy_j': initial, 'final_energy_j': final,
            'relative_energy_drift': abs(final-initial)/initial if initial else 0.}


def metrics(labels, probabilities):
    if not isinstance(labels,list) or len(labels)>128:
        raise ValueError('invalid labels')
    return binary_metrics(labels, vector(probabilities))


OPERATIONS = {'describe': ('CORE',describe), 'dot': ('TITAN',dot),
              'polynomial': ('NEWTON',polynomial), 'oscillator': ('COSMOS',oscillator),
              'metrics': ('PROMETHEUS',metrics), 'matrix_product': ('TITAN',matrix_product),
              'linear_system': ('NEWTON',linear_system), 'damped_oscillator': ('COSMOS',damped_oscillator), 'linear_fit': ('PROMETHEUS',linear_fit),
              'exact_polynomial': ('NEWTON',exact_polynomial), 'heat_diffusion': ('COSMOS',heat_diffusion),
              'bootstrap_mean': ('ORACLE',bootstrap_mean), 'evaluate_linear': ('PROMETHEUS',evaluate_linear),
              'batch_statistics': ('TITAN',batch_statistics), 'dense_evaluate': ('PROMETHEUS',dense_evaluate),
              'heat_grid': ('COSMOS',heat_grid), 'wave_line': ('COSMOS',wave_line)}


def canonical(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    if len(raw.encode()) > 65536:
        raise ValueError('report budget exceeded')
    return raw


def validate_plan(plan):
    """Validate and snapshot a bounded plan without running any operations."""
    if not isinstance(plan,list) or not 1 <= len(plan) <= 16:
        raise ValueError('invalid plan size')
    plan = json.loads(canonical(plan))
    seen=set()
    for item in plan:
        if not isinstance(item,dict) or set(item)!={'id','operation','parameters'}:
            raise ValueError('invalid plan item')
        key, op, params = item['id'],item['operation'],item['parameters']
        if not isinstance(key,str) or not 1<=len(key)<=64 or key in seen or not isinstance(op,str) or op not in OPERATIONS or not isinstance(params,dict):
            raise ValueError('invalid ID, operation or parameters')
        for v in params.values():
            if isinstance(v,dict) and '$ref' in v:
                if set(v)!={'$ref','field'} or not isinstance(v['$ref'],str) or v['$ref'] not in seen or not isinstance(v['field'],str) or not 1<=len(v['field'])<=64:
                    raise ValueError('invalid earlier result reference')
        seen.add(key)
    return plan


def run_plan(plan):
    """Run only listed operations; return ordered results and content fingerprint."""
    plan = validate_plan(plan)
    results=[]; prior={}
    for item in plan:
        module,func=OPERATIONS[item['operation']]
        try:
            params={}
            for k,v in item['parameters'].items():
                if isinstance(v,dict) and '$ref' in v:
                    source=prior.get(v['$ref'],{}).get(v['field'])
                    if type(source) not in (int,float) or not math.isfinite(source):
                        raise ValueError('unavailable numeric scalar reference')
                    v=source
                params[k]=v
            result=func(**params); canonical(result)
            prior[item['id']]=result
            record={'status':'ok','result':result}
        except (ValueError,TypeError,ArithmeticError):
            record={'status':'error','error':'invalid parameters or numeric budget'}
        results.append({'id':item['id'],'module':module,**record})
    report={'version':VERSION,'plan':plan,'results':results}
    return {'report':report,'sha256':hashlib.sha256(canonical(report).encode()).hexdigest()}


def verify_report(envelope):
    if not isinstance(envelope,dict) or set(envelope)!={'report','sha256'}:
        return False
    try:
        return hashlib.sha256(canonical(envelope['report']).encode()).hexdigest()==envelope['sha256']
    except (ValueError,TypeError,ArithmeticError):
        return False

"""Bounded scalar affine ODE integration with analytic reference diagnostics."""
import math

MAX_ATTEMPTS = 4096
MAX_STEP = 0.5
MIN_STEP = 1e-12


def _number(value, lower, upper):
    if type(value) not in (int, float) or not lower <= value <= upper:
        raise ValueError('invalid ODE numeric parameter')
    return float(value)


def _checked(value):
    if not math.isfinite(value) or abs(value) > 1e13:
        raise ValueError('ODE state or arithmetic budget exceeded')
    return value


def _rk4(y, h, a, b):
    def slope(v):
        return _checked(a*v+b)
    k1 = slope(y)
    k2 = slope(_checked(y+h*k1/2))
    k3 = slope(_checked(y+h*k2/2))
    k4 = slope(_checked(y+h*k3))
    return _checked(y+h*math.fsum((k1,2*k2,2*k3,k4))/6)


def _reference(initial, a, b, time):
    z = a*time
    # expm1 avoids cancellation near a=0; the limiting ratio is 1.
    ratio = math.expm1(z)/z if z else 1.0
    return _checked(math.fsum((initial*math.exp(z), b*time*ratio)))


def affine_ode(initial, rate, forcing, duration, absolute_tolerance=1e-9,
               relative_tolerance=1e-9, initial_step=0.25, max_attempts=1024):
    """Solve y'=rate*y+forcing from t=0 to duration using adaptive RK4.

    Step doubling estimates local error, not a rigorous global error bound.
    The accepted state is the two-half-step approximation. The independent
    analytic reference is evaluated at the time actually reached.
    """
    y0 = _number(initial,-1000,1000)
    a = _number(rate,-2,2)
    b = _number(forcing,-1000,1000)
    end = _number(duration,1e-6,10)
    atol = _number(absolute_tolerance,1e-12,1e-2)
    rtol = _number(relative_tolerance,1e-12,1e-2)
    h = _number(initial_step,1e-6,MAX_STEP)
    if type(max_attempts) is not int or not 1<=max_attempts<=MAX_ATTEMPTS:
        raise ValueError('invalid ODE attempt budget')
    t,y = 0.0,y0
    accepted = rejected = attempts = 0
    max_accepted_error = 0.0
    last_error = None
    reason = 'attempt_limit'
    while attempts < max_attempts and t < end:
        remaining = end-t
        step = min(h,remaining)
        if (step < MIN_STEP and step != remaining) or t+step == t:
            reason = 'step_limit'
            break
        coarse = _rk4(y,step,a,b)
        half = _rk4(y,step/2,a,b)
        fine = _rk4(half,step/2,a,b)
        error = abs(fine-coarse)/15
        scale = atol+rtol*max(abs(y),abs(fine))
        normalized = error/scale
        attempts += 1
        last_error = normalized
        if normalized <= 1:
            t = end if step == remaining else t+step
            y = fine
            accepted += 1
            max_accepted_error = max(max_accepted_error,normalized)
        else:
            rejected += 1
        factor = 2.0 if normalized == 0 else min(2.0,max(0.2,0.9*normalized**(-0.2)))
        h = min(MAX_STEP,step*factor)
    reached = t == end
    if reached:
        reason = 'endpoint_reached'
    reference = _reference(y0,a,b,t)
    return {'method':'rk4_step_doubling','time':t,'target_time':end,
            'value':y,'reference':reference,'reference_abs_error':abs(y-reference),
            'reached_end':reached,'reason':reason,'attempts':attempts,
            'accepted_steps':accepted,'rejected_steps':rejected,
            'rhs_evaluations':12*attempts,'last_normalized_error':last_error,
            'max_accepted_normalized_error':max_accepted_error if accepted else None,
            'absolute_tolerance':atol,'relative_tolerance':rtol,
            'global_error_certified':False}

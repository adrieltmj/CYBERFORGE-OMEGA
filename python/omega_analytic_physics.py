"""Closed-form reference for an ideal, undamped linear oscillator."""
import math
from omega_primitives import number

def oscillator_analytic(mass,stiffness,position,velocity,duration):
    m,k,x,v,t=map(number,(mass,stiffness,position,velocity,duration))
    if min(m,k)<=0 or t<0:
        raise ValueError('invalid oscillator configuration')
    w2=k/m
    if not 1e-12<=w2<=1e8:
        raise ValueError('frequency outside reference budget')
    w=math.sqrt(w2)
    phase=w*t
    if phase>1e6:
        raise ValueError('phase outside reference budget')
    cs,sn=math.cos(phase),math.sin(phase)
    end_x=x*cs+v/w*sn
    end_v=v*cs-w*x*sn
    e0=.5*(k*x*x+m*v*v)
    e1=.5*(k*end_x*end_x+m*end_v*end_v)
    if not all(math.isfinite(z) for z in (end_x,end_v,e0,e1)):
        raise ValueError('nonfinite physical reference')
    return dict(time_s=t,position_m=end_x,velocity_m_s=end_v,
                angular_frequency_rad_s=w,initial_energy_j=e0,final_energy_j=e1,
                relative_energy_drift=abs(e1-e0)/e0 if e0 else 0.,
                method='closed_form_undamped_linear_oscillator',units='SI')

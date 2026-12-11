"""Bounded periodic scalar conservation laws using finite-volume fluxes."""
import math
from omega_simulation import _number, _integer

MAX_CELLS = 128
MAX_STEPS = 2048
MAX_SAMPLES = 64


def _godunov(left, right):
    """Exact scalar Godunov flux for f(u)=u*u/2."""
    if left <= right:
        if left >= 0:
            return .5*left*left
        if right <= 0:
            return .5*right*right
        return 0.0
    return .5*(left if left+right >= 0 else right)**2


def _solve(initial, spacing, dt, steps, sample_every, diffusivity, speed):
    if not isinstance(initial,list) or not 3<=len(initial)<=MAX_CELLS:
        raise ValueError('invalid periodic cell count')
    u = [_number(x,-1000,1000) for x in initial]
    dx = _number(spacing,1e-5,1000)
    dt = _number(dt,1e-8,100)
    nu = _number(diffusivity,0,1000)
    steps = _integer(steps,1,MAX_STEPS)
    stride = _integer(sample_every,1,MAX_STEPS)
    if (steps+stride-1)//stride+1>MAX_SAMPLES:
        raise ValueError('fluid diagnostic sample budget exceeded')
    n = len(u)
    lo,hi = min(u),max(u)
    burgers = speed is None
    velocity_bound = max(abs(lo),abs(hi)) if burgers else abs(speed)
    courant = velocity_bound*dt/dx
    diffusion = nu*dt/(dx*dx)
    if courant+2*diffusion>1:
        raise ValueError('combined advection-diffusion stability budget exceeded')
    def integral(x):
        return dx*math.fsum(x)
    def energy(x):
        return .5*dx*math.fsum(v*v for v in x)
    def variation(x):
        return math.fsum(abs(x[(i+1)%n]-x[i]) for i in range(n))
    total0,energy0,tv0 = integral(u),energy(u),variation(u)
    drift = overshoot = energy_increase = tv_increase = 0.0
    peak_courant = courant
    def sample(i):
        return {'time_s':i*dt,'integral':integral(u),'quadratic_integral':energy(u),
                'total_variation':variation(u),'minimum':min(u),'maximum':max(u)}
    history = [sample(0)]
    for step in range(1,steps+1):
        local_courant = max(map(abs,u))*dt/dx if burgers else courant
        peak_courant = max(peak_courant,local_courant)
        if local_courant+2*diffusion>1+1e-12:
            raise ValueError('runtime stability budget exceeded')
        flux = []
        for i,left in enumerate(u):
            right = u[(i+1)%n]
            advective = _godunov(left,right) if burgers else speed*(left if speed>=0 else right)
            flux.append(advective-nu*(right-left)/dx)
        updated = [u[i]-(dt/dx)*(flux[i]-flux[i-1]) for i in range(n)]
        if not all(math.isfinite(x) for x in updated):
            raise ValueError('nonfinite fluid state')
        current_energy,current_tv = energy(updated),variation(updated)
        drift = max(drift,abs(integral(updated)-total0))
        overshoot = max(overshoot,lo-min(updated),max(updated)-hi)
        energy_increase = max(energy_increase,current_energy-energy(u))
        tv_increase = max(tv_increase,current_tv-variation(u))
        u = updated
        if step%stride==0 or step==steps:
            history.append(sample(step))
    return {'method':'finite_volume_godunov_diffusion' if burgers else 'finite_volume_upwind_diffusion',
            'boundary':'periodic','values':u,'cell_count':n,'spacing_m':dx,'domain_length_m':n*dx,
            'dt_s':dt,'time_s':steps*dt,'steps':steps,'cell_updates':steps*n,
            'diffusivity_m2_s':nu,'max_courant':peak_courant,'diffusion_number':diffusion,
            'max_combined_stability_number':peak_courant+2*diffusion,
            'initial_integral':total0,'final_integral':integral(u),
            'max_absolute_integral_drift':drift,'initial_quadratic_integral':energy0,
            'final_quadratic_integral':energy(u),'initial_total_variation':tv0,
            'final_total_variation':variation(u),'max_step_quadratic_increase':energy_increase,
            'max_step_variation_increase':tv_increase,'max_initial_range_overshoot':overshoot,
            'diagnostics':history,'continuous_accuracy_certified':False,
            'navier_stokes_solver':False}


def advection_diffusion_1d(initial, speed, diffusivity=0.0,
                           spacing=1.0, dt=.1, steps=100, sample_every=10):
    """u_t + speed*u_x = diffusivity*u_xx, periodic cell averages.

    Speed in m/s, diffusivity in m^2/s; scalar units supplied by caller.
    The quadratic integral is a scalar norm diagnostic, not physical energy.
    """
    speed = _number(speed,-1000,1000)
    result = _solve(initial,spacing,dt,steps,sample_every,diffusivity,speed)
    result.update(equation='linear_advection_diffusion',speed_m_s=speed,
                  value_unit='user_defined')
    return result


def viscous_burgers_1d(initial, viscosity=.01, spacing=1.0, dt=.1,
                       steps=100, sample_every=10):
    """u_t + (u^2/2)_x = viscosity*u_xx, periodic velocity field.

    Velocity in m/s and kinematic viscosity in m^2/s. Scalar Burgers
    equation, not the incompressible/compressible Navier–Stokes equations.
    """
    result = _solve(initial,spacing,dt,steps,sample_every,viscosity,None)
    result.update(equation='viscous_burgers',value_unit='m/s')
    return result

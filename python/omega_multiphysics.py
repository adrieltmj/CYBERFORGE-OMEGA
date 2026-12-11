"""Bounded thermomechanical and fluid-solid thermal coupling in SI units."""
import math
from omega_simulation import _number, _integer


def _schedule(dt, steps, sample_every, max_steps):
    h = _number(dt,1e-7,10)
    n = _integer(steps,1,max_steps)
    stride = _integer(sample_every,1,max_steps)
    if (n+stride-1)//stride+1>64:
        raise ValueError('multiphysics sample budget exceeded')
    return h,n,stride


def thermomechanical_oscillator(mass, stiffness, damping, position, velocity,
                                temperature, heat_capacity, dt=.01,
                                steps=200, sample_every=10):
    """Damped spring with all viscous dissipation stored in an insulated body.

    Constant coefficients; temperature does not affect mechanical properties.
    Symmetric exact damping half-steps around velocity Verlet. Heat capacity
    in J/K; stored thermal energy is relative to initial temperature.
    """
    m = _number(mass,.001,1000)
    k = _number(stiffness,.001,10000)
    c = _number(damping,0,1000)
    x = _number(position,-100,100)
    v = _number(velocity,-100,100)
    t0 = _number(temperature,1,5000)
    capacity = _number(heat_capacity,.001,1e8)
    h,n,stride = _schedule(dt,steps,sample_every,4096)
    if h*math.sqrt(k/m)>.1:
        raise ValueError('mechanical time step budget exceeded')
    factor = math.exp(-c*h/(2*m))
    loss_fraction = -math.expm1(-c*h/m)
    heat = 0.0
    def mechanical():
        return .5*(m*v*v+k*x*x)
    initial = mechanical()
    drift = 0.0
    def sample(i):
        return {'time_s':i*h,'position_m':x,'velocity_m_s':v,
                'temperature_k':t0+heat/capacity,'mechanical_energy_j':mechanical(),
                'stored_heat_j':heat}
    history = [sample(0)]
    for i in range(1,n+1):
        heat += .5*m*v*v*loss_fraction
        v *= factor
        v -= .5*h*k*x/m
        x += h*v
        v -= .5*h*k*x/m
        heat += .5*m*v*v*loss_fraction
        v *= factor
        if not all(math.isfinite(z) for z in (x,v,heat,t0+heat/capacity)):
            raise ValueError('nonfinite thermomechanical state')
        drift = max(drift,abs(math.fsum((mechanical(),heat,-initial))))
        if i%stride==0 or i==n:
            history.append(sample(i))
    return {'method':'split_damping_verlet_thermal_storage','time_s':n*h,
            'steps':n,'position_m':x,'velocity_m_s':v,'temperature_k':t0+heat/capacity,
            'initial_mechanical_energy_j':initial,'final_mechanical_energy_j':mechanical(),
            'stored_heat_j':heat,'energy_balance_residual_j':math.fsum((mechanical(),heat,-initial)),
            'max_absolute_energy_balance_residual_j':drift,'trajectory':history,
            'thermal_feedback':False,'insulated':True,'continuous_accuracy_certified':False}


def coupled_thermal_transport(fluid_temperature, solid_temperature, speed,
                              fluid_diffusivity, solid_diffusivity,
                              fluid_capacity, solid_capacity, conductance,
                              spacing=1.,dt=.1,steps=100,sample_every=10):
    """Periodic 1D two-temperature model with prescribed fluid velocity.

    Capacities are J/(m K), conductance is W/(m K), all constant. Fluid
    advects and diffuses; solid diffuses. Exact local heat exchange in
    symmetric half steps surrounds conservative explicit transport.
    No flow feedback, pressure, or external heat source.
    """
    if (not isinstance(fluid_temperature,list) or not 3<=len(fluid_temperature)<=128
            or not isinstance(solid_temperature,list)
            or len(solid_temperature)!=len(fluid_temperature)):
        raise ValueError('invalid coupled thermal grid')
    f = [_number(x,1,5000) for x in fluid_temperature]
    s = [_number(x,1,5000) for x in solid_temperature]
    v = _number(speed,-1000,1000)
    af = _number(fluid_diffusivity,0,1000)
    ass = _number(solid_diffusivity,0,1000)
    cf = _number(fluid_capacity,.001,1e8)
    cs = _number(solid_capacity,.001,1e8)
    g = _number(conductance,0,1e8)
    dx = _number(spacing,1e-5,1000)
    h,n,stride = _schedule(dt,steps,sample_every,2048)
    c = abs(v)*h/dx
    rf,rs = af*h/(dx*dx),ass*h/(dx*dx)
    if c+2*rf>1 or 2*rs>1:
        raise ValueError('coupled transport stability budget exceeded')
    count = len(f)
    exchanged = -math.expm1(-.5*h*g*(1/cf+1/cs))
    # Local exchange is exact for the two constant heat capacities.
    def exchange(f,s):
        difference = [exchanged*(a-b) for a,b in zip(f,s)]
        return ([a-cs/(cf+cs)*d for a,d in zip(f,difference)],
                [b+cf/(cf+cs)*d for b,d in zip(s,difference)])
    def transport(u,c,r,direction):
        return [(1-c-2*r)*u[i]+(c+r)*u[(i-direction)%count]+r*u[(i+direction)%count]
                for i in range(count)]
    def energy():
        return dx*math.fsum((cf*math.fsum(f),cs*math.fsum(s)))
    initial = energy()
    low,high = min(f+s),max(f+s)
    drift = overshoot = 0.0
    def sample(i):
        return {'time_s':i*h,'fluid_mean_k':math.fsum(f)/count,
                'solid_mean_k':math.fsum(s)/count,'total_thermal_energy_j':energy()}
    history = [sample(0)]
    for i in range(1,n+1):
        f,s = exchange(f,s)
        f = transport(f,c,rf,1 if v>=0 else -1)
        s = transport(s,0,rs,1)
        f,s = exchange(f,s)
        if not all(math.isfinite(z) for z in f+s):
            raise ValueError('nonfinite coupled thermal state')
        drift = max(drift,abs(energy()-initial))
        overshoot = max(overshoot,low-min(f+s),max(f+s)-high)
        if i%stride==0 or i==n:
            history.append(sample(i))
    return {'method':'split_exact_exchange_upwind_diffusion','boundary':'periodic',
            'cell_count':count,'steps':n,'time_s':n*h,'fluid_temperature_k':f,
            'solid_temperature_k':s,'initial_thermal_energy_j':initial,
            'final_thermal_energy_j':energy(),'max_absolute_energy_drift_j':drift,
            'max_relative_energy_drift':drift/initial,'max_temperature_overshoot_k':overshoot,
            'fluid_stability_number':c+2*rf,'solid_stability_number':2*rs,
            'diagnostics':history,'flow_feedback':False,'continuous_accuracy_certified':False}

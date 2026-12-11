"""Bounded conservative classical mechanics in SI units."""
import math
from omega_simulation import _number, _integer

MAX_STEPS = 4096
MAX_SAMPLES = 96


def _schedule(dt, steps, sample_every, frequency_bound):
    dt = _number(dt,1e-7,10)
    steps = _integer(steps,1,MAX_STEPS)
    stride = _integer(sample_every,1,MAX_STEPS)
    if dt*frequency_bound>.1:
        raise ValueError('mechanical time step exceeds frequency budget')
    if (steps+stride-1)//stride+1>MAX_SAMPLES:
        raise ValueError('trajectory sample budget exceeded')
    return dt,steps,stride


def _integrate(q,v,acceleration,energy,dt,steps,stride):
    """Velocity Verlet for position-dependent conservative acceleration."""
    initial = energy(q,v)
    max_drift = 0.0
    samples = [{'time_s':0.0,'position':q[:],'velocity':v[:],'energy_j':initial}]
    a = acceleration(q)
    for i in range(1,steps+1):
        half = [w+.5*dt*g for w,g in zip(v,a)]
        q = [x+dt*w for x,w in zip(q,half)]
        a = acceleration(q)
        v = [w+.5*dt*g for w,g in zip(half,a)]
        current = energy(q,v)
        if not all(math.isfinite(x) for x in q+v+a+[current]):
            raise ValueError('nonfinite mechanical state')
        max_drift = max(max_drift,abs(current-initial))
        if i%stride==0 or i==steps:
            samples.append({'time_s':i*dt,'position':q[:],'velocity':v[:],
                            'energy_j':current})
    return {'method':'velocity_verlet','dt_s':dt,'steps':steps,
            'time_s':dt*steps,'position':q,'velocity':v,'trajectory':samples,
            'initial_energy_j':initial,'final_energy_j':current,
            'max_absolute_energy_drift_j':max_drift,
            'max_relative_energy_drift':max_drift/initial if initial else None,
            'continuous_accuracy_certified':False}


def nonlinear_pendulum(length, mass, angle, angular_velocity=0.0,
                       gravity=9.80665, dt=.01, steps=200, sample_every=10):
    """Ideal point mass on a rigid massless rod, without damping or forcing.

    Angle in radians from downward vertical; angular velocity rad/s.
    Potential zero at the downward equilibrium. Angles are not wrapped.
    """
    length = _number(length,.01,1000)
    mass = _number(mass,.001,1000)
    gravity = _number(gravity,.001,100)
    angle = _number(angle,-100,100)
    speed = _number(angular_velocity,-100,100)
    frequency = math.sqrt(gravity/length)
    dt,steps,stride = _schedule(dt,steps,sample_every,frequency)
    def acceleration(q):
        return [-gravity/length*math.sin(q[0])]
    def energy(q,v):
        return .5*mass*length*length*v[0]**2+2*mass*gravity*length*math.sin(q[0]/2)**2
    out = _integrate([angle],[speed],acceleration,energy,dt,steps,stride)
    out.update(system='ideal_nonlinear_pendulum',position_unit='rad',
               velocity_unit='rad/s',angle_rad=out['position'][0],
               angular_velocity_rad_s=out['velocity'][0],
               small_angle_period_s=2*math.pi/frequency,
               frequency_bound_rad_s=frequency)
    return out


def coupled_spring_chain(masses, stiffnesses, displacements, velocities,
                         dt=.01, steps=200, sample_every=10):
    """Fixed-end linear spring chain; n masses and n+1 spring constants.

    Displacements from equilibrium in metres, velocities in m/s, masses
    in kg, stiffnesses in N/m. Zero stiffness disconnects an edge.
    """
    if not isinstance(masses,list) or not 1<=len(masses)<=8:
        raise ValueError('invalid mass count')
    n = len(masses)
    if (not isinstance(stiffnesses,list) or len(stiffnesses)!=n+1
            or not isinstance(displacements,list) or len(displacements)!=n
            or not isinstance(velocities,list) or len(velocities)!=n):
        raise ValueError('incompatible spring chain dimensions')
    m = [_number(x,.001,1000) for x in masses]
    k = [_number(x,0,10000) for x in stiffnesses]
    q = [_number(x,-100,100) for x in displacements]
    v = [_number(x,-100,100) for x in velocities]
    # Gershgorin upper bound for the mass-scaled squared-frequency spectrum.
    bound = math.sqrt(max(2*(k[i]+k[i+1])/m[i] for i in range(n)))
    dt,steps,stride = _schedule(dt,steps,sample_every,bound)
    def acceleration(q):
        x = [0.0]+q+[0.0]
        return [(k[i]*(x[i]-x[i+1])+k[i+1]*(x[i+2]-x[i+1]))/m[i]
                for i in range(n)]
    def energy(q,v):
        x = [0.0]+q+[0.0]
        return .5*math.fsum([*(a*b*b for a,b in zip(m,v)),
                             *(k[i]*(x[i+1]-x[i])**2 for i in range(n+1))])
    out = _integrate(q,v,acceleration,energy,dt,steps,stride)
    out.update(system='fixed_end_linear_spring_chain',position_unit='m',
               velocity_unit='m/s',mass_count=n,frequency_bound_rad_s=bound)
    return out

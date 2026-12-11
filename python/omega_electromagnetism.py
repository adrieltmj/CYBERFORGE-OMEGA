"""Bounded electrostatics and nonrelativistic charged-particle dynamics."""
import math
from omega_simulation import _number, _integer

COULOMB_K = 8.9875517923e9
SPEED_LIMIT = .01*299792458.0


def _vector(value, limit):
    if not isinstance(value,list) or len(value)!=3:
        raise ValueError('expected three-dimensional vector')
    return [_number(x,-limit,limit) for x in value]


def _dot(a,b):
    return math.fsum(x*y for x,y in zip(a,b))


def _cross(a,b):
    return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]


def electrostatic_field(charges, positions, points, minimum_distance=1e-6):
    """Vacuum Coulomb field and potential from prescribed point charges.

    SI units; no screening, conductors or time-varying sources.
    Reject observation points within the explicit exclusion radius.
    """
    if (not isinstance(charges,list) or not 1<=len(charges)<=16
            or not isinstance(positions,list) or len(positions)!=len(charges)
            or not isinstance(points,list) or not 1<=len(points)<=64):
        raise ValueError('invalid electrostatic configuration')
    q = [_number(x,-1,1) for x in charges]
    sources = [_vector(x,1e6) for x in positions]
    probes = [_vector(x,1e6) for x in points]
    radius = _number(minimum_distance,1e-9,1e3)
    fields,potentials = [],[]
    nearest = math.inf
    for point in probes:
        contributions = []
        phi = []
        for charge,source in zip(q,sources):
            delta = [x-y for x,y in zip(point,source)]
            distance = math.hypot(*delta)
            if distance<radius:
                raise ValueError('observation inside charge exclusion radius')
            nearest = min(nearest,distance)
            phi.append(COULOMB_K*charge/distance)
            factor = COULOMB_K*charge/(distance**3)
            contributions.append([factor*x for x in delta])
        fields.append([math.fsum(row[i] for row in contributions) for i in range(3)])
        potentials.append(math.fsum(phi))
    return {'method':'coulomb_superposition','points_m':probes,
            'electric_field_v_m':fields,'potential_v':potentials,
            'field_magnitude_v_m':[math.hypot(*v) for v in fields],
            'source_count':len(q),'point_count':len(probes),
            'minimum_source_distance_m':nearest,'exclusion_radius_m':radius,
            'coulomb_constant':COULOMB_K,'medium':'vacuum',
            'self_consistent_fields':False,'accuracy_certified':False}


def charged_particle_uniform(charge, mass, position, velocity, electric_field,
                             magnetic_field, dt=.01, steps=100, sample_every=10):
    """Nonrelativistic Lorentz force in externally imposed uniform fields.

    Boris velocity update with trapezoidal position advance. SI units.
    Electric work uses the actual numerical displacement; magnetic field
    does no physical work. The work-energy residual is a numerical diagnostic.
    """
    q = _number(charge,-1,1)
    m = _number(mass,1e-30,1000)
    qm = q/m
    if abs(qm)>1e12:
        raise ValueError('charge-to-mass budget exceeded')
    x,v = _vector(position,1e6),_vector(velocity,SPEED_LIMIT)
    e,b = _vector(electric_field,1e6),_vector(magnetic_field,100)
    h = _number(dt,1e-15,10)
    steps = _integer(steps,1,4096)
    stride = _integer(sample_every,1,4096)
    if (steps+stride-1)//stride+1>96:
        raise ValueError('particle sample budget exceeded')
    gyro = abs(qm)*math.hypot(*b)
    if h*gyro>.1:
        raise ValueError('cyclotron time step budget exceeded')
    if math.hypot(*v)+abs(qm)*math.hypot(*e)*h*steps>SPEED_LIMIT:
        raise ValueError('nonrelativistic speed budget exceeded')
    x0 = x[:]
    initial = .5*m*_dot(v,v)
    t = [qm*h*w/2 for w in b]
    s = [2*w/(1+_dot(t,t)) for w in t]
    kick = [qm*h*w/2 for w in e]
    drift = 0.0
    max_speed = math.hypot(*v)
    def sample(i):
        return {'time_s':i*h,'position_m':x[:],'velocity_m_s':v[:],
                'kinetic_energy_j':.5*m*_dot(v,v)}
    history = [sample(0)]
    for i in range(1,steps+1):
        minus = [a+c for a,c in zip(v,kick)]
        prime = [a+c for a,c in zip(minus,_cross(minus,t))]
        plus = [a+c for a,c in zip(minus,_cross(prime,s))]
        new_v = [a+c for a,c in zip(plus,kick)]
        x = [a+.5*h*(w+z) for a,w,z in zip(x,v,new_v)]
        v = new_v
        speed = math.hypot(*v)
        if not all(math.isfinite(a) for a in x+v) or speed>SPEED_LIMIT*(1+1e-12):
            raise ValueError('invalid nonrelativistic particle state')
        max_speed = max(max_speed,speed)
        work = q*_dot(e,[a-c for a,c in zip(x,x0)])
        final = .5*m*_dot(v,v)
        drift = max(drift,abs(math.fsum((final,-initial,-work))))
        if i%stride==0 or i==steps:
            history.append(sample(i))
    return {'method':'boris_uniform_fields','position_m':x,'velocity_m_s':v,
            'time_s':steps*h,'dt_s':h,'steps':steps,'trajectory':history,
            'cyclotron_angular_frequency_rad_s':gyro,'gyro_step_number':h*gyro,
            'initial_kinetic_energy_j':initial,'final_kinetic_energy_j':final,
            'electric_work_j':work,'work_energy_residual_j':math.fsum((final,-initial,-work)),
            'max_absolute_work_energy_residual_j':drift,'maximum_speed_m_s':max_speed,
            'nonrelativistic_speed_limit_m_s':SPEED_LIMIT,
            'relativistic':False,'self_consistent_fields':False,
            'continuous_accuracy_certified':False}

"""Bounded Newtonian gravity in normalized units (G=1)."""
import math
from omega_simulation import _number, _integer
from omega_electromagnetism import _vector, _dot, _cross


def _difference(a,b):
    return [x-y for x,y in zip(a,b)]


def orbital_elements(relative_position, relative_velocity, mu=1.0):
    """Instantaneous two-body osculating invariants, normalized units.

    mu is the gravitational parameter G*(m1+m2). No orientation angles:
    avoids singular conventions for circular, equatorial and radial orbits.
    """
    r = _vector(relative_position,1e4)
    v = _vector(relative_velocity,1e4)
    mu = _number(mu,1e-6,1e6)
    radius = math.hypot(*r)
    if radius<1e-6:
        raise ValueError('orbital radius below minimum')
    speed = math.hypot(*v)
    kinetic = .5*_dot(v,v)
    potential = mu/radius
    energy = kinetic-potential
    h = _cross(r,v)
    hn = math.hypot(*h)
    ev = [a/mu-b/radius for a,b in zip(_cross(v,h),r)]
    eccentricity = math.hypot(*ev)
    # Relative near-parabolic tolerance; avoid ill-conditioned semimajor axis.
    near = abs(energy)<=1e-12*max(kinetic,potential)
    radial = hn<=1e-12*radius*max(speed,1e-12)
    kind = 'near_parabolic' if near else 'elliptic' if energy<0 else 'hyperbolic'
    axis = None if near else -mu/(2*energy)
    period = 2*math.pi*math.sqrt(axis**3/mu) if kind=='elliptic' and not radial else None
    return {'method':'two_body_osculating_invariants','units':'normalized_gravity_G_one',
            'radius':radius,'speed':speed,'mu':mu,'specific_energy':energy,
            'specific_angular_momentum':h,'eccentricity_vector':ev,
            'eccentricity':eccentricity,'orbit_type':kind,'radial_degenerate':radial,
            'semimajor_axis':axis,'semilatus_rectum':hn*hn/mu,
            'periapsis':None if radial else hn*hn/(mu*(1+eccentricity)),
            'apoapsis':axis*(1+eccentricity) if kind=='elliptic' and not radial else None,
            'period':period,'circular_speed':math.sqrt(potential),
            'escape_speed':math.sqrt(2*potential),'relativistic':False}


def gravity_nbody(masses, positions, velocities, dt=.01, steps=200,
                  sample_every=10, minimum_distance=.01):
    """Direct pairwise Newtonian gravity; velocity Verlet, no softening.

    All bodies move, G=1. Reject close encounters or undersampled
    pair dynamics at evaluated nodes; not continuous collision detection.
    Tracks energy, total momentum and angular momentum at every step.
    """
    if not isinstance(masses,list) or not 2<=len(masses)<=8:
        raise ValueError('invalid gravity body count')
    n = len(masses)
    if (not isinstance(positions,list) or len(positions)!=n
            or not isinstance(velocities,list) or len(velocities)!=n):
        raise ValueError('invalid gravity state dimensions')
    m = [_number(x,1e-6,1e6) for x in masses]
    q = [_vector(x,1e4) for x in positions]
    v = [_vector(x,1e4) for x in velocities]
    dt = _number(dt,1e-7,1)
    steps = _integer(steps,1,4096)
    stride = _integer(sample_every,1,4096)
    exclusion = _number(minimum_distance,1e-6,100)
    if (steps+stride-1)//stride+1>48:
        raise ValueError('gravity sample budget exceeded')
    pairs = [(i,j) for i in range(n) for j in range(i+1,n)]
    nearest = math.inf
    max_step = 0.0

    def forces(q,v):
        nonlocal nearest,max_step
        a = [[0.0]*3 for _ in m]
        potential = []
        for i,j in pairs:
            d = _difference(q[j],q[i])
            r = math.hypot(*d)
            if r<exclusion:
                raise ValueError('gravity encounter inside exclusion radius')
            nearest = min(nearest,r)
            local = dt*max(math.sqrt((m[i]+m[j])/r**3),
                           math.hypot(*_difference(v[j],v[i]))/r)
            max_step = max(max_step,local)
            if local>.05:
                raise ValueError('gravity encounter time step budget exceeded')
            f = [x/r**3 for x in d]
            for k in range(3):
                a[i][k] += m[j]*f[k]
                a[j][k] -= m[i]*f[k]
            potential.append(-m[i]*m[j]/r)
        return a,math.fsum(potential)

    def invariants(q,v,potential):
        kinetic = .5*math.fsum(w*_dot(z,z) for w,z in zip(m,v))
        momentum = [math.fsum(m[i]*v[i][k] for i in range(n)) for k in range(3)]
        cross = [_cross(x,y) for x,y in zip(q,v)]
        angular = [math.fsum(m[i]*cross[i][k] for i in range(n)) for k in range(3)]
        center = [math.fsum(m[i]*q[i][k] for i in range(n))/math.fsum(m) for k in range(3)]
        energy = kinetic+potential
        return {'energy':energy,'kinetic_energy':kinetic,'potential_energy':potential,
                'momentum':momentum,'angular_momentum':angular,'center_of_mass':center}

    a,pot = forces(q,v)
    initial = invariants(q,v,pot)
    scale = initial['kinetic_energy']+abs(initial['potential_energy'])
    max_energy = max_momentum = max_angular = 0.0
    def sample(i,current):
        return {'time':i*dt,'positions':[row[:] for row in q],
                'energy':current['energy'],'momentum':current['momentum'],
                'angular_momentum':current['angular_momentum']}
    history = [sample(0,initial)]
    current = initial
    for i in range(1,steps+1):
        half = [[x+.5*dt*g for x,g in zip(w,b)] for w,b in zip(v,a)]
        q = [[x+dt*w for x,w in zip(r,z)] for r,z in zip(q,half)]
        a,pot = forces(q,half)
        v = [[x+.5*dt*g for x,g in zip(w,b)] for w,b in zip(half,a)]
        if any(not math.isfinite(x) for row in q+v for x in row):
            raise ValueError('nonfinite gravity state')
        current = invariants(q,v,pot)
        max_energy = max(max_energy,abs(current['energy']-initial['energy']))
        max_momentum = max(max_momentum,math.hypot(*_difference(current['momentum'],initial['momentum'])))
        max_angular = max(max_angular,math.hypot(*_difference(current['angular_momentum'],initial['angular_momentum'])))
        if i%stride==0 or i==steps:
            history.append(sample(i,current))
    return {'method':'direct_pairwise_velocity_verlet','units':'normalized_gravity_G_one',
            'body_count':n,'dt':dt,'steps':steps,'time':steps*dt,'positions':q,'velocities':v,
            'initial_invariants':initial,'final_invariants':current,'trajectory':history,
            'max_absolute_energy_drift':max_energy,'scaled_energy_drift':max_energy/scale,
            'max_momentum_drift':max_momentum,'max_angular_momentum_drift':max_angular,
            'minimum_evaluated_pair_distance':nearest,'exclusion_radius':exclusion,
            'max_pair_step_number':max_step,'pair_force_evaluations':len(pairs)*(steps+1),
            'relativistic':False,'collision_resolution':False,
            'continuous_accuracy_certified':False}

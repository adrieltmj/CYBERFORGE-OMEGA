"""Scientific simulations in consistent user-selected units.

No external data, arbitrary force expressions, or unbounded integration.
"""
import math
from omega_high_compute import _number,_vector,_matrix,_check_finite


def _positive(v,minimum=1e-12):
    x=_number(v)
    if x<minimum: raise ValueError('positive coefficient required')
    return x


def _schedule(steps,sample_every,limit):
    if type(steps) is not int or not 1<=steps<=limit:
        raise ValueError('invalid step count')
    if type(sample_every) is not int or not 1<=sample_every<=steps or (steps+sample_every-1)//sample_every>64:
        raise ValueError('invalid trajectory sampling budget')


def gravity_nbody(masses,positions,velocities,dt,steps,gravitational_constant=1.,softening=.01,sample_every=16):
    """Velocity Verlet for isolated softened Newtonian point masses in 3D."""
    m=_vector(masses,16);n=len(m)
    q=_matrix(positions,16,3);v=_matrix(velocities,16,3)
    h=_positive(dt);g=_positive(gravitational_constant);eps=_positive(softening,1e-6)
    _schedule(steps,sample_every,4096)
    if n<2 or len(q)!=n or len(v)!=n or len(q[0])!=3 or len(v[0])!=3 or min(m)<=0:
        raise ValueError('invalid body configuration')
    if steps*n*(n-1)//2>300000 or h*math.sqrt(g*math.fsum(m)/eps**3)>.25:
        raise ValueError('pair work or conservative timestep budget exceeded')

    def forces(pos):
        acc=[[0.,0.,0.] for _ in m];potential=0.
        for i in range(n):
            for j in range(i+1,n):
                d=[pos[j][k]-pos[i][k] for k in range(3)]
                radius=math.hypot(*d,eps)
                inv=g/radius**3
                potential-=g*m[i]*m[j]/radius
                for k in range(3):
                    f=inv*d[k]
                    acc[i][k]+=m[j]*f
                    acc[j][k]-=m[i]*f
        _check_finite([potential,*[x for row in acc for x in row]])
        return acc,potential

    def diagnostics(pos,vel,potential):
        kinetic=math.fsum(.5*mass*math.fsum(x*x for x in row) for mass,row in zip(m,vel))
        momentum=[math.fsum(m[i]*vel[i][k] for i in range(n)) for k in range(3)]
        energy=kinetic+potential
        _check_finite([kinetic,energy,*momentum,*[x for row in pos+vel for x in row]])
        return energy,momentum

    acc,potential=forces(q);e0,p0=diagnostics(q,v,potential)
    track=[[0.,*q[0]]];energies=[[0.,e0]]
    max_drift=0.;energy_scale=max(abs(e0),abs(potential),1e-30)
    for step in range(1,steps+1):
        half=[[v[i][k]+.5*h*acc[i][k] for k in range(3)] for i in range(n)]
        q=[[q[i][k]+h*half[i][k] for k in range(3)] for i in range(n)]
        _check_finite([x for row in q for x in row])
        acc,potential=forces(q)
        v=[[half[i][k]+.5*h*acc[i][k] for k in range(3)] for i in range(n)]
        energy,momentum=diagnostics(q,v,potential)
        max_drift=max(max_drift,abs(energy-e0)/energy_scale)
        if step%sample_every==0 or step==steps:
            track.append([step*h,*q[0]]);energies.append([step*h,energy])
    return dict(positions=q,velocities=v,trajectory=track,tracked_body=0,energy_history=energies,
                initial_energy=e0,final_energy=energy,relative_energy_drift=abs(energy-e0)/energy_scale,
                max_relative_energy_drift=max_drift,momentum_drift=math.hypot(*(a-b for a,b in zip(momentum,p0))),
                time=steps*h,bodies=n,method='velocity_verlet_softened',units='consistent_input_units')


def heat_volume(initial,shape,ratio=.12,steps=40):
    """Explicit 3D diffusion on cubic cells with six fixed boundary faces.

    Flattened indexing: (z * height + y) * width + x.
    ratio = diffusivity * dt / dx**2; stability requires ratio <= 1/6.
    """
    if not isinstance(shape,list) or len(shape)!=3 or any(type(n) is not int or not 3<=n<=12 for n in shape):
        raise ValueError('invalid volume shape')
    depth,height,width=shape;count=depth*height*width
    u=_vector(initial,1728);r=_positive(ratio)
    if len(u)!=count or r>1/6 or type(steps) is not int or not 1<=steps<=512 or steps*count>500000:
        raise ValueError('invalid diffusion configuration or work budget')
    lo,hi=min(u),max(u);v=u[:];plane=height*width
    for _ in range(steps):
        for z in range(1,depth-1):
            for y in range(1,height-1):
                for x in range(1,width-1):
                    i=z*plane+y*width+x
                    v[i]=(1-6*r)*u[i]+r*math.fsum(u[j] for j in (i-1,i+1,i-width,i+width,i-plane,i+plane))
        u,v=v,u
    _check_finite(u)
    tolerance=1e-12*max(1.,abs(lo),abs(hi))
    if min(u)<lo-tolerance or max(u)>hi+tolerance: raise ValueError('diffusion maximum principle violated')
    mid=depth//2
    section=[u[mid*plane+y*width:mid*plane+(y+1)*width] for y in range(height)]
    return dict(temperature=u,shape=shape[:],central_slice=section,slice_z=mid,minimum=min(u),maximum=max(u),
                initial_min=lo,initial_max=hi,steps=steps,ratio=r,method='explicit_3d_fixed_boundary')


def coupled_oscillators(masses,springs,positions,velocities,dt,steps,sample_every=16):
    """Free-end 1D chain with positive nearest-neighbour Hooke springs.

    No external force or damping. Rest displacements are zero in the
    relative-coordinate model; use consistent units.
    """
    m=_vector(masses,32);n=len(m)
    k=_vector(springs,31);q=_vector(positions,32);v=_vector(velocities,32);h=_positive(dt)
    _schedule(steps,sample_every,8192)
    if n<2 or len(k)!=n-1 or len(q)!=n or len(v)!=n or min(m)<=0 or min(k)<=0:
        raise ValueError('invalid chain configuration')
    bound=max(2*((k[i-1] if i else 0.)+(k[i] if i<n-1 else 0.))/m[i] for i in range(n))
    if h*math.sqrt(bound)>.2 or n*steps>262144:
        raise ValueError('chain timestep or work budget exceeded')

    def acceleration(pos):
        force=[0.]*n
        for i,stiffness in enumerate(k):
            f=stiffness*(pos[i+1]-pos[i]);force[i]+=f;force[i+1]-=f
        return [f/mass for f,mass in zip(force,m)]

    def energy(pos,vel):
        return math.fsum([*(.5*mass*x*x for mass,x in zip(m,vel)),
                          *(.5*k[i]*(pos[i+1]-pos[i])**2 for i in range(n-1))])

    a=acceleration(q);e0=energy(q,v);p0=math.fsum(x*y for x,y in zip(m,v))
    track=[[0.,q[0],v[0]]];history=[[0.,e0]];max_drift=0.
    for step in range(1,steps+1):
        half=[x+.5*h*y for x,y in zip(v,a)]
        q=[x+h*y for x,y in zip(q,half)]
        a=acceleration(q);v=[x+.5*h*y for x,y in zip(half,a)]
        e=energy(q,v);_check_finite([*q,*v,e])
        max_drift=max(max_drift,abs(e-e0)/max(abs(e0),1e-30))
        if step%sample_every==0 or step==steps:
            track.append([step*h,q[0],v[0]]);history.append([step*h,e])
    return dict(positions=q,velocities=v,trajectory=track,tracked_body=0,energy_history=history,
                initial_energy=e0,final_energy=e,max_relative_energy_drift=max_drift,
                momentum_drift=abs(math.fsum(x*y for x,y in zip(m,v))-p0),time=steps*h,
                method='velocity_verlet_spring_chain',units='consistent_input_units')

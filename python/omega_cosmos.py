"""Bounded finite-difference heat and wave experiments on uniform grids."""
import math
from omega_science_plus import _values


def heat_grid(initial, ratio=.2, steps=40):
    return _heat_grid(initial,ratio,steps)


def _heat_grid(initial, ratio=.2, steps=40, *, progress=None):
    """2D diffusion, fixed boundary, ratio = alpha*dt/dx**2 on square cells."""
    if not isinstance(initial,list) or not 3<=len(initial)<=16:
        raise ValueError('invalid grid height')
    u=[_values(row,3) for row in initial]
    h,w=len(u),len(u[0])
    if w>16 or any(len(row)!=w for row in u) or type(ratio) not in (int,float) or not 0<ratio<=.25 or type(steps) is not int or not 1<=steps<=256:
        raise ValueError('invalid diffusion configuration')
    lo=min(map(min,u)); hi=max(map(max,u))
    v=[row[:] for row in u]
    center=1-4*ratio
    if progress is not None: progress(0,steps,u)
    for step in range(1,steps+1):
        for i in range(1,h-1):
            for j in range(1,w-1):
                v[i][j]=center*u[i][j]+ratio*(u[i-1][j]+u[i+1][j]+u[i][j-1]+u[i][j+1])
        u,v=v,u
        if progress is not None and (step%((steps+15)//16)==0 or step==steps): progress(step,steps,u)
    return {'temperature_grid':u,'steps':steps,'ratio':ratio,'initial_min':lo,'initial_max':hi,'minimum':min(map(min,u)),'maximum':max(map(max,u))}


def wave_line(initial, courant=.5, steps=40):
    return _wave_line(initial,courant,steps)


def _wave_line(initial, courant=.5, steps=40, *, progress=None):
    """1D wave, fixed zero endpoints, zero initial velocity; dimensionless energy."""
    a=_values(initial,3)
    if a[0]!=0 or a[-1]!=0 or type(courant) not in (int,float) or not 0<courant<=1 or type(steps) is not int or not 1<=steps<=512:
        raise ValueError('invalid wave configuration')
    r=courant**2
    b=[0.]+[a[i]+.5*r*(a[i-1]-2*a[i]+a[i+1]) for i in range(1,len(a)-1)]+[0.]
    def energy(p,q):
        return .5*(math.fsum((y-x)**2 for x,y in zip(p,q))+r*math.fsum((p[i+1]-p[i])*(q[i+1]-q[i]) for i in range(len(p)-1)))
    e0=energy(a,b)
    c=[0.]*len(a)
    if progress is not None:
        progress(0,steps,a)
        if steps==1 or 1%((steps+15)//16)==0: progress(1,steps,b)
    for step in range(2,steps+1):
        for i in range(1,len(b)-1):
            c[i]=2*b[i]-a[i]+r*(b[i-1]-2*b[i]+b[i+1])
        a,b,c=b,c,a
        if progress is not None and (step%((steps+15)//16)==0 or step==steps): progress(step,steps,b)
    e1=energy(a,b)
    return {'displacement':b,'steps':steps,'courant':courant,'initial_discrete_energy':e0,'final_discrete_energy':e1,'absolute_energy_drift':abs(e1-e0)}

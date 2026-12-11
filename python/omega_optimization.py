"""Bounded optimization of explicit mathematical objectives, not arbitrary code."""
import math
from omega_high_compute import _matrix,_vector,_number,_check_finite

MAX_WORK=2_000_000


def prepare_box(matrix,rhs,lower,upper,ridge=.01,iterations=256,tolerance=1e-8):
    a=_matrix(matrix,128,32);b=_vector(rhs,128)
    lo=_vector(lower,32);hi=_vector(upper,32)
    m,n=len(a),len(a[0])
    reg=_number(ridge);tol=_number(tolerance)
    if len(b)!=m or len(lo)!=n or len(hi)!=n or any(l>h for l,h in zip(lo,hi)):
        raise ValueError('invalid optimization dimensions or bounds')
    if not 0<=reg<=1e6 or not 1e-12<=tol<=.1 or type(iterations) is not int or not 1<=iterations<=1024:
        raise ValueError('invalid optimization settings')
    if (iterations+2)*m*n>MAX_WORK: raise ValueError('optimization work budget exceeded')
    return a,b,lo,hi,reg,tol


def box_least_squares(matrix,rhs,lower,upper,ridge=.01,iterations=256,tolerance=1e-8):
    """Minimize 0.5*||Ax-b||² + 0.5*ridge*||x||² over componentwise bounds.

    Projected gradient uses a conservative Lipschitz bound. Convexity gives
    a first-order lower-bound estimate; this is a floating-point diagnostic,
    not a rigorous interval-arithmetic certificate.
    """
    a,b,lo,hi,reg,tol=prepare_box(matrix,rhs,lower,upper,ridge,iterations,tolerance)
    n=len(lo);cols=list(zip(*a))
    lipschitz=math.fsum(v*v for row in a for v in row)+reg
    x=[min(h,max(l,0.)) for l,h in zip(lo,hi)]
    def evaluate(x):
        residual=[math.fsum([*(v*w for v,w in zip(row,x)),-target]) for row,target in zip(a,b)]
        obj=.5*math.fsum([*(v*v for v in residual),*(reg*v*v for v in x)])
        gradient=[math.fsum([*(v*w for v,w in zip(col,residual)),reg*x[i]]) for i,col in enumerate(cols)]
        gap=math.fsum(g*(v-(l if g>=0 else h)) for g,v,l,h in zip(gradient,x,lo,hi))
        _check_finite([obj,gap,*gradient])
        return obj,gradient,max(0.,gap)
    initial,gradient,gap=evaluate(x);obj=initial;history=[obj];used=0
    for i in range(1,iterations+1):
        if gap<=tol*max(1.,abs(obj)) or lipschitz==0: break
        next_x=[min(h,max(l,v-g/lipschitz)) for v,g,l,h in zip(x,gradient,lo,hi)]
        if next_x==x: break
        candidate,next_gradient,next_gap=evaluate(next_x)
        # Do not accept an increase beyond roundoff. Keep best feasible iterate.
        if candidate>obj: break
        x,obj,gradient,gap=next_x,candidate,next_gradient,next_gap
        used=i
        if i%max(1,(iterations+63)//64)==0: history.append(obj)
    if history[-1]!=obj: history.append(obj)
    return dict(solution=x,objective=obj,initial_objective=initial,
                estimated_lower_bound=max(0.,obj-gap),optimality_gap_estimate=gap,
                converged=gap<=tol*max(1.,abs(obj)),iterations=used,
                objective_history=history,method='projected_gradient_convex_box',
                certificate='floating_point_first_order_estimate')


def prepare_allocation(weights,values,capacity):
    if not isinstance(weights,list) or not isinstance(values,list) or not 1<=len(weights)<=64 or len(weights)!=len(values):
        raise ValueError('invalid allocation item count')
    if type(capacity) is not int or not 0<=capacity<=4096:
        raise ValueError('invalid capacity')
    if any(type(w) is not int or not 1<=w<=4096 for w in weights) or any(type(v) is not int or not 0<=v<=1_000_000 for v in values):
        raise ValueError('invalid integer weight or value')
    return weights[:],values[:]


def resource_allocate(weights,values,capacity):
    """Exact 0/1 knapsack using descending-capacity dynamic programming.

    Each item is either chosen once or omitted. Ties prefer the smaller
    total weight, then a deterministic earlier DP state.
    """
    w,v=prepare_allocation(weights,values,capacity)
    # DP at exact occupied weight, unreachable states use None.
    dp=[None]*(capacity+1);dp[0]=(0,0)
    for i,(weight,value) in enumerate(zip(w,v)):
        for j in range(capacity,weight-1,-1):
            old=dp[j-weight]
            if old is None: continue
            score=old[0]+value
            if dp[j] is None or score>dp[j][0]:
                dp[j]=(score,old[1]|(1<<i))
    best=max((j for j in range(capacity+1) if dp[j] is not None),key=lambda j:(dp[j][0],-j))
    score,mask=dp[best]
    selected=[i for i in range(len(w)) if mask&(1<<i)]
    if sum(w[i] for i in selected)!=best or sum(v[i] for i in selected)!=score or best>capacity:
        raise ValueError('allocation reconstruction mismatch')
    return dict(selected_indices=selected,total_value=score,total_weight=best,
                unused_capacity=capacity-best,optimal=True,method='exact_integer_knapsack',
                reachable_weights=sum(state is not None for state in dp))

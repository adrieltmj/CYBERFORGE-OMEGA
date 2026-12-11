"""Bounded exact rational search for violations of declared model properties."""
import itertools
from fractions import Fraction
from omega_genesis import _hash,_text
from omega_genesis_model import preview_model,number,evaluate_expr
from omega_genesis_dimensions import check_dimensions
from omega_cpu_policy import AdmissionPaused
from omega_workbench import canonical

MAX_POINTS=64
MAX_AXES=3
POLICY='exact_grid_counterexample_v1'

def prepare_search(spec):
    if not isinstance(spec,dict) or set(spec)!={'model','hypothesis_id','axes','fixed','property'}:
        raise ValueError('invalid counterexample search')
    if len(canonical(spec).encode())>32000:raise ValueError('search input byte budget')
    p=preview_model(spec['model'],spec['hypothesis_id']);m=p['model']
    dims=check_dimensions(m,spec['hypothesis_id'])
    if not dims['all_consistent']:raise ValueError('coherent SI model required')
    variables={v['name']:v for v in m['variables']}
    axes=spec['axes']
    if not isinstance(axes,list) or not 1<=len(axes)<=MAX_AXES:raise ValueError('one to three search axes required')
    seen=set();normalized=[];levels=[]
    for a in axes:
        if not isinstance(a,dict) or set(a)!={'name','samples'}:raise ValueError('axis schema')
        key=a['name'];n=a['samples']
        if not isinstance(key,str) or key not in variables or key in seen or type(n) is not int or not 2<=n<=9:
            raise ValueError('invalid search axis or sample count')
        seen.add(key);v=variables[key];lo,hi=number(v['lower']),number(v['upper'])
        if lo==hi:raise ValueError('search axis must have nonzero range')
        grid=[lo+(hi-lo)*Fraction(i,n-1) for i in range(n)]
        if lo<0<hi and 0 not in grid:grid.append(Fraction(0))
        grid=sorted(set(grid))
        normalized.append(dict(name=key,samples=n));levels.append(grid)
    fixed=spec['fixed']
    if not isinstance(fixed,dict) or set(fixed)!=variables.keys()-seen:
        raise ValueError('remaining variables must be fixed')
    frozen={}
    for k,v in fixed.items():
        q=number(v);b=variables[k]
        if not number(b['lower'])<=q<=number(b['upper']):raise ValueError('fixed input outside domain')
        frozen[k]=str(q)
    total=1
    for grid in levels:total*=len(grid)
    if total>MAX_POINTS:raise ValueError('grid exceeds 64-point budget')
    prop=spec['property']
    if not isinstance(prop,dict) or set(prop)!={'output','lower','upper','require_defined'}:
        raise ValueError('property schema')
    out=prop['output']
    if not isinstance(out,str) or out not in m['outputs'] or type(prop['require_defined']) is not bool:
        raise ValueError('invalid property output or definedness flag')
    lo,hi=number(prop['lower']),number(prop['upper'])
    if lo>hi:raise ValueError('reversed property bounds')
    # The grid is fixed before execution; explicit input bounds include zero probes.
    points=[dict(**frozen,**{a['name']:str(v) for a,v in zip(normalized,values)})
            for values in itertools.product(*levels)]
    # Reject grids whose exact interpolation exceeds the public input number budget.
    for point in points:
        for value in point.values():number(value)
    normalized_spec=dict(model=m,hypothesis_id=spec['hypothesis_id'],axes=normalized,
                         fixed=frozen,property=dict(output=out,lower=str(lo),upper=str(hi),
                                                   require_defined=prop['require_defined']))
    body=dict(schema=1,policy=POLICY,spec=normalized_spec,model_sha256=p['model_sha256'],
              dimensions_sha256=dims['sha256'],points=points)
    return dict(**body,search_sha256=_hash(body),point_count=len(points),executed=False,
                proof_of_universal_property=False)

def _point(m,point,output):
    env={k:number(v) for k,v in point.items()}
    env.update({p['name']:number(p['value']) for p in m['parameters']})
    for equation in m['equations']:
        try:env[equation['name']]=evaluate_expr(equation['expr'],env)
        except ZeroDivisionError:return 'division_by_zero',None,equation['name']
        except ValueError:return 'arithmetic_budget_exceeded',None,equation['name']
    return 'defined',env[output],None

def run_search(spec,search_sha256,confirm,*,admit=None):
    if confirm is not True:raise ValueError('explicit search authorization required')
    p=prepare_search(spec)
    if search_sha256!=p['search_sha256']:raise ValueError('search changed after preview')
    m=p['spec']['model'];prop=p['spec']['property'];rows=[];paused=False
    lo,hi=map(Fraction,(prop['lower'],prop['upper']))
    for i,point in enumerate(p['points']):
        status='not_attempted';value=None;failed=None
        if not paused:
            try:
                if admit is not None:admit()
            except AdmissionPaused:paused=True
            else:status,value,failed=_point(m,point,prop['output'])
        verdict='inconclusive'
        if status=='defined':
            verdict='counterexample' if value<lo or value>hi else 'within_bounds'
        elif status=='division_by_zero' and prop['require_defined']:
            verdict='counterexample'
        rows.append(dict(index=i,inputs=point,status=status,
                         value=None if value is None else str(value),
                         failed_equation=failed,verdict=verdict))
    witnesses=[r['index'] for r in rows if r['verdict']=='counterexample']
    incomplete=any(r['verdict']=='inconclusive' for r in rows)
    conclusion=('counterexample_found' if witnesses else
                'search_incomplete' if incomplete else 'none_found_on_sampled_grid')
    result=dict(schema=1,policy=POLICY,search_sha256=search_sha256,
                specification=p['spec'],model_sha256=p['model_sha256'],
                dimensions_sha256=p['dimensions_sha256'],rows=rows,
                witness_indices=witnesses,point_count=len(rows),
                attempted=sum(r['status']!='not_attempted' for r in rows),
                resource_paused=paused,conclusion=conclusion,
                executed=True,independently_verified=False,empirical_validation=False,
                proof_of_universal_property=False,persisted=False,
                limitation='Finite grid search in a declared rational model. A division by zero violates a definedness claim only for this equation graph. A budget failure is not a mathematical counterexample. No physical falsification or universal proof.')
    result['sha256']=_hash(result)
    if len(canonical(result).encode())>524288:raise ValueError('search result byte budget')
    return result

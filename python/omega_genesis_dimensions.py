"""Coherent SI dimension checking, not a physical theory validator."""
import re
from types import MappingProxyType
from omega_genesis import _hash
from omega_genesis_model import preview_model,evaluate_model

BASE=('kg','m','s','A','K','mol','cd')
ZERO=(0,)*7
def vector(*args):
    return tuple(args)+(0,)*(7-len(args))
def combine(a,b,sign=1):
    d=tuple(x+sign*y for x,y in zip(a,b))
    if any(abs(x)>256 for x in d):raise ValueError('dimension exponent budget')
    return d
def power(a,n):
    d=tuple(x*n for x in a)
    if any(abs(x)>256 for x in d):raise ValueError('dimension exponent budget')
    return d
UNITS=MappingProxyType({
    **{name:tuple(int(i==j) for i in range(7)) for j,name in enumerate(BASE)},
    '1':ZERO,'rad':ZERO,'sr':ZERO,
    'Hz':vector(0,0,-1),'N':vector(1,1,-2),'Pa':vector(1,-1,-2),
    'J':vector(1,2,-2),'W':vector(1,2,-3),'C':vector(0,0,1,1),
    'V':vector(1,2,-3,-1),'ohm':vector(1,2,-3,-2),
    'S':vector(-1,-2,3,2),'F':vector(-1,-2,4,2),
    'Wb':vector(1,2,-2,-1),'T':vector(1,0,-2,-1),
    'H':vector(1,2,-2,-2),'lm':vector(0,0,0,0,0,0,1),
    'lx':vector(0,-2,0,0,0,0,1),'Bq':vector(0,0,-1),
    'Gy':vector(0,2,-2),'Sv':vector(0,2,-2),'kat':vector(0,0,-1,0,0,1)
})
def parse_unit(unit):
    """Only coherent scale-one units, left associative * and /, signed powers.
    No parentheses, prefixes, offsets, or implicit conversions.
    """
    if not isinstance(unit,str) or not 1<=len(unit)<=64:
        raise ValueError('unit length')
    parts=re.split(r'([*/])',unit)
    if len(parts)>15:raise ValueError('unit factor budget')
    d=ZERO;sign=1
    for i,part in enumerate(parts):
        if i%2:
            sign=1 if part=='*' else -1
            continue
        match=re.fullmatch(r'([A-Za-z]+|1)(?:\^([+-]?[0-8]))?',part)
        if not match or match[1] not in UNITS:raise ValueError('unsupported coherent SI unit')
        n=int(match[2] or '1')
        d=combine(d,power(UNITS[match[1]],n),sign)
    return d

def _dimension(node,env):
    op=node[0]
    if op=='const':return ZERO
    if op=='var':
        d=env[node[1]]
        if d is None:raise ValueError('dependency_not_checked')
        return d
    a=_dimension(node[1],env)
    if op=='neg':return a
    if op=='pow':return power(a,node[2])
    b=_dimension(node[2],env)
    if op in ('add','sub'):
        if a!=b:raise ValueError('addition_or_subtraction_dimension_mismatch')
        return a
    return combine(a,b,-1 if op=='div' else 1)

def _display(d):
    return None if d is None else dict(zip(BASE,d))

def check_dimensions(model,hypothesis_id=None):
    p=preview_model(model,hypothesis_id);m=p['model'];env={};rows=[]
    for x in m['variables']+m['parameters']:
        try:d=parse_unit(x['unit']);status='pass'
        except ValueError:d=None;status='unsupported_unit'
        env[x['name']]=d
        rows.append(dict(symbol=x['name'],unit=x['unit'],status=status,
                         declared_dimension=_display(d),computed_dimension=None))
    for e in m['equations']:
        d=None;actual=None
        try:d=parse_unit(e['unit'])
        except ValueError:status='unsupported_unit'
        else:
            try:actual=_dimension(e['expr'],env)
            except ValueError as exc:
                reason=str(exc)
                status=reason if reason in ('dependency_not_checked','addition_or_subtraction_dimension_mismatch') else 'dimension_budget_exceeded'
            else:status='pass' if actual==d else 'output_dimension_mismatch'
        # Never propagate a declared dimension from an inconsistent equation.
        env[e['name']]=actual if status=='pass' else None
        rows.append(dict(symbol=e['name'],unit=e['unit'],status=status,
                         declared_dimension=_display(d),computed_dimension=_display(actual)))
    result=dict(schema=1,model_sha256=p['model_sha256'],hypothesis_id=hypothesis_id,
                checks=rows,all_consistent=all(r['status']=='pass' for r in rows),
                supported_units=sorted(UNITS),executed=False,
                unit_system='coherent_SI_scale_one',scientific_validity_proven=False,
                limitation='Dimensional homogeneity only. No unit conversion, quantity-kind, sign, domain, conservation or experimental validation. rad and sr are dimensionless.')
    result['sha256']=_hash(result)
    return result

def evaluate_physical(model,points,model_sha256,dimensions_sha256,confirm,hypothesis_id=None):
    if confirm is not True:raise ValueError('explicit evaluation required')
    review=check_dimensions(model,hypothesis_id)
    if review['model_sha256']!=model_sha256 or review['sha256']!=dimensions_sha256:
        raise ValueError('dimension review changed')
    if not review['all_consistent']:raise ValueError('dimension checks not passed')
    r=evaluate_model(model,points,model_sha256,True,hypothesis_id)
    r.pop('sha256')
    r.update(unit_labels_checked=True,dimensions_sha256=review['sha256'],
             dimensionally_consistent=True,
             limitation='Exact rational evaluation of dimensionally homogeneous coherent SI equations. Not independent verification or proof of physical validity.')
    r['sha256']=_hash(r)
    return r

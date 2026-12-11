"""Bounded exact rational equation graphs. No eval, exec or arbitrary functions."""
import re
import json
from fractions import Fraction
from omega_genesis import _hash,_text,_id
from omega_workbench import canonical
from omega_aegis import unique_object,reject_constant,_finite_float

MAX_NODES=128
MAX_BITS=2048
MAX_DEPTH=12
MAX_POINTS=32
OPS={'add','sub','mul','div','pow','neg'}

def number(v):
    if type(v) is int and abs(v)<=10**60: return Fraction(v)
    if isinstance(v,str) and len(v)<=257 and re.fullmatch(r'[+-]?[0-9]+(?:/[1-9][0-9]*|\.[0-9]+)?',v):
        q=Fraction(v)
        if len(str(abs(q.numerator)))<=128 and len(str(q.denominator))<=128:return q
    raise ValueError('use an exact integer or rational string')

def bounded(q):
    if max(q.numerator.bit_length(),q.denominator.bit_length())>MAX_BITS:
        raise ValueError('rational growth budget exceeded')
    return q

def name(v):
    if not isinstance(v,str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}',v):
        raise ValueError('invalid symbol')
    return v

def expression(node,known,counter,depth=0):
    counter[0]+=1
    if counter[0]>MAX_NODES or depth>MAX_DEPTH:
        raise ValueError('expression complexity budget')
    if not isinstance(node,list) or not node or not isinstance(node[0],str):
        raise ValueError('expression node required')
    op=node[0]
    if op=='const' and len(node)==2:return ['const',str(number(node[1]))]
    if op=='var' and len(node)==2 and name(node[1]) in known:return node[:]
    if op not in OPS:raise ValueError('unknown or unbound expression')
    if op=='neg' and len(node)==2:return [op,expression(node[1],known,counter,depth+1)]
    if op=='pow' and len(node)==3 and type(node[2]) is int and -8<=node[2]<=8:
        return [op,expression(node[1],known,counter,depth+1),node[2]]
    if op in ('add','sub','mul','div') and len(node)==3:
        return [op,expression(node[1],known,counter,depth+1),expression(node[2],known,counter,depth+1)]
    raise ValueError('invalid operation arity or exponent')

def normalize(model):
    if not isinstance(model,dict) or set(model)!={'title','variables','parameters','equations','outputs'}:
        raise ValueError('invalid model schema')
    if len(canonical(model).encode())>16000:raise ValueError('model byte budget')
    title=_text(model['title'],160);known=set();variables=[];parameters=[];equations=[]
    def symbol(v):
        n=name(v)
        if n in known:raise ValueError('duplicate symbol')
        return n
    if not isinstance(model['variables'],list) or not 1<=len(model['variables'])<=8:
        raise ValueError('variable count')
    for v in model['variables']:
        if not isinstance(v,dict) or set(v)!={'name','lower','upper','unit'}:raise ValueError('variable schema')
        n=symbol(v['name']);lo=number(v['lower']);hi=number(v['upper'])
        if lo>hi:raise ValueError('reversed domain')
        variables.append(dict(name=n,lower=str(lo),upper=str(hi),unit=_text(v['unit'],64)));known.add(n)
    if not isinstance(model['parameters'],list) or len(model['parameters'])>8:
        raise ValueError('parameter count')
    for p in model['parameters']:
        if not isinstance(p,dict) or set(p)!={'name','value','unit'}:raise ValueError('parameter schema')
        n=symbol(p['name']);parameters.append(dict(name=n,value=str(number(p['value'])),unit=_text(p['unit'],64)));known.add(n)
    if not isinstance(model['equations'],list) or not 1<=len(model['equations'])<=12:
        raise ValueError('equation count')
    counter=[0]
    for e in model['equations']:
        if not isinstance(e,dict) or set(e)!={'name','expr','unit'}:raise ValueError('equation schema')
        n=symbol(e['name']);expr=expression(e['expr'],known,counter)
        equations.append(dict(name=n,expr=expr,unit=_text(e['unit'],64)));known.add(n)
    outputs=model['outputs'];computed={e['name'] for e in equations}
    if not isinstance(outputs,list) or not 1<=len(outputs)<=6 or any(not isinstance(o,str) or o not in computed for o in outputs) or len(set(outputs))!=len(outputs):
        raise ValueError('invalid outputs')
    result=dict(title=title,variables=variables,parameters=parameters,equations=equations,outputs=outputs[:])
    if len(canonical(result).encode())>16000:raise ValueError('normalized model byte budget')
    return result

def parse_model(text):
    text=_text(text,16000)
    return json.loads(text,object_pairs_hook=unique_object,parse_constant=reject_constant,parse_float=_finite_float)

def preview_model(model,hypothesis_id=None):
    if hypothesis_id is not None:_id(hypothesis_id)
    model=normalize(model)
    spec=dict(schema=1,hypothesis_id=hypothesis_id,model=model)
    return dict(**spec,model_sha256=_hash(spec),executed=False,exact_rational=True,
                max_points=MAX_POINTS,unit_labels_checked=False,scientific_validity_proven=False)

def evaluate_expr(node,env):
    op=node[0]
    if op=='const':return number(node[1])
    if op=='var':return env[node[1]]
    a=evaluate_expr(node[1],env)
    if op=='neg':return bounded(-a)
    if op=='pow':
        if max(a.numerator.bit_length(),a.denominator.bit_length())*abs(node[2])>MAX_BITS:
            raise ValueError('power growth budget')
        return bounded(a**node[2])
    b=evaluate_expr(node[2],env)
    if op=='add':q=a+b
    elif op=='sub':q=a-b
    elif op=='mul':q=a*b
    else:q=a/b
    return bounded(q)

def evaluate_model(model,points,model_sha256,confirm,hypothesis_id=None):
    if confirm is not True:raise ValueError('explicit evaluation required')
    p=preview_model(model,hypothesis_id)
    if p['model_sha256']!=model_sha256:raise ValueError('model changed since preview')
    m=p['model'];variables={v['name']:v for v in m['variables']}
    if not isinstance(points,list) or not 1<=len(points)<=MAX_POINTS:
        raise ValueError('point count')
    # Validate all inputs before doing any computation.
    validated=[]
    for point in points:
        if not isinstance(point,dict) or set(point)!=variables.keys():raise ValueError('point symbols mismatch')
        env={}
        for key,v in point.items():
            q=number(v);bounds=variables[key]
            if not number(bounds['lower'])<=q<=number(bounds['upper']):raise ValueError('point outside declared domain')
            env[key]=q
        validated.append(env)
    rows=[]
    for env in validated:
        inputs={k:str(v) for k,v in env.items()}
        env.update({x['name']:number(x['value']) for x in m['parameters']})
        try:
            for e in m['equations']:env[e['name']]=evaluate_expr(e['expr'],env)
        except (ZeroDivisionError,ValueError):
            rows.append(dict(inputs=inputs,status='undefined_or_budget_exceeded',outputs=None))
        else:
            rows.append(dict(inputs=inputs,status='ok',outputs={k:str(env[k]) for k in m['outputs']}))
    result=dict(schema=1,model_sha256=model_sha256,hypothesis_id=hypothesis_id,rows=rows,
                exact_rational=True,executed=True,all_points_defined=all(r['status']=='ok' for r in rows),
                unit_labels_checked=False,independently_verified=False,scientific_validity_proven=False,
                persisted=False,limitation='Exact arithmetic within the supplied equations; not a test of physical truth or dimensional consistency.')
    result['sha256']=_hash(result)
    return result

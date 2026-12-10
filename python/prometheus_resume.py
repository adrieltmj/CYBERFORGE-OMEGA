"""Bounded deterministic full-batch linear regression with resumable Adam."""
import hashlib
import json
import math
from prometheus_math import Adam, finite


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def _data(rows, targets):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 64 or not isinstance(targets, list) or len(rows) != len(targets):
        raise ValueError('invalid dataset')
    if not isinstance(rows[0], list) or not 1 <= len(rows[0]) <= 8:
        raise ValueError('invalid feature width')
    width = len(rows[0])
    if any(not isinstance(r, list) or len(r) != width for r in rows):
        raise ValueError('ragged dataset')
    x = [list(map(finite,r)) for r in rows]; y = list(map(finite,targets))
    if any(abs(v)>10 for r in x for v in r) or any(abs(v)>100 for v in y):
        raise ValueError('dataset budget exceeded')
    return x,y


def linear_fit(rows, targets, epochs=100, rate=.05, checkpoint=None):
    """Resume on identical data and settings; loss is measured on training data."""
    x,y = _data(rows,targets); size = len(x[0])+1
    rate = finite(rate)
    if type(epochs) is not int or not 1 <= epochs <= 200:
        raise ValueError('invalid epoch count')
    opt = Adam(size,rate=rate); p = [0.]*size
    fingerprint = _digest([x,y])
    if checkpoint is not None:
        if not isinstance(checkpoint,dict) or set(checkpoint)!={'schema','data','rate','parameters','m','v','steps','sha256'}:
            raise ValueError('invalid checkpoint schema')
        body = {k:v for k,v in checkpoint.items() if k!='sha256'}
        if type(body['schema']) is not int or body['schema']!=1 or body['data']!=fingerprint or body['rate']!=rate:
            raise ValueError('checkpoint configuration mismatch')
        steps = body['steps']
        if type(steps) is not int or not 1<=steps<=10000-epochs:
            raise ValueError('invalid checkpoint step count')
        arrays=[]
        for key in ('parameters','m','v'):
            values=body[key]
            if not isinstance(values,list) or len(values)!=size:
                raise ValueError('invalid checkpoint vector')
            arrays.append(list(map(finite,values)))
        if any(abs(v)>1e12 for a in arrays for v in a) or min(arrays[2])<0 or _digest(body)!=checkpoint['sha256']:
            raise ValueError('invalid checkpoint values or checksum')
        p,opt._m,opt._v=arrays; opt.steps=steps
    def errors():
        return [math.fsum(a*b for a,b in zip(r,p[:-1]))+p[-1]-t for r,t in zip(x,y)]
    def mse(e): return math.fsum(v*v for v in e)/len(e)
    before=mse(errors())
    for _ in range(epochs):
        e=errors()
        g=[2*math.fsum(r[j]*v for r,v in zip(x,e))/len(e) for j in range(size-1)]
        g.append(2*math.fsum(e)/len(e))
        p=opt.step(p,g)
    state={'schema':1,'data':fingerprint,'rate':rate,'parameters':p,'m':opt._m[:],'v':opt._v[:],'steps':opt.steps}
    return {'weights':p[:-1],'bias':p[-1],'training_mse_before':before,'training_mse_after':mse(errors()),
            'checkpoint':dict(state,sha256=_digest(state))}

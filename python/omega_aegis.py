"""Local HTTP framing and bounded request-body reception."""
import json
import math
import re
import time

def allowed_headers(headers,port,post=False):
    host=f'127.0.0.1:{port}'
    hosts=headers.get_all('Host',[])
    origins=headers.get_all('Origin',[])
    sites=headers.get_all('Sec-Fetch-Site',[])
    if hosts!=[host] or len(origins)>1 or len(sites)>1:
        return False
    if sites and sites[0] not in ('same-origin','none'):
        return False
    return origins==['http://'+host] if post else origins in ([],['http://'+host])

def unique_object(pairs):
    out={}
    for key,value in pairs:
        if key in out: raise ValueError('duplicate JSON key')
        out[key]=value
    return out

def reject_constant(value):
    raise ValueError('nonfinite JSON constant')

def _finite_float(value):
    v=float(value)
    if not math.isfinite(v): raise ValueError('nonfinite JSON number')
    return v

def read_payload(headers,stream,connection,limit,*,timeout=5.,clock=time.monotonic):
    lengths=headers.get_all('Content-Length',[])
    if len(lengths)!=1 or not re.fullmatch(r'[0-9]{1,6}',lengths[0]) or headers.get_all('Transfer-Encoding',[]):
        raise ValueError('invalid body framing')
    size=int(lengths[0])
    if not 0<size<=limit or headers.get_all('Content-Type',[])!=['application/json'] or headers.get_all('Content-Encoding',[]):
        raise ValueError('invalid body')
    deadline=clock()+timeout
    chunks=[];remaining=size
    original=connection.gettimeout()
    try:
        while remaining:
            left=deadline-clock()
            if left<=0: raise TimeoutError('request body deadline')
            connection.settimeout(left)
            raw=stream.read1(min(8192,remaining))
            if not raw: raise ValueError('incomplete request body')
            chunks.append(raw);remaining-=len(raw)
        if clock()>deadline: raise TimeoutError('request body deadline')
    finally:
        connection.settimeout(original)
    return json.loads(b''.join(chunks).decode('utf-8'),object_pairs_hook=unique_object,
                      parse_constant=reject_constant,parse_float=_finite_float)

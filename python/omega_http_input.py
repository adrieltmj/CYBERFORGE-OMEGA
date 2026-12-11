"""Strict input admission for the loopback scientific HTTP service."""
import json
import math
import re

MAX_DEPTH = 48
MAX_NODES = 65536
MAX_INTEGER_DIGITS = 1024


def allowed_origin(headers, port, *, post=False):
    """Exactly one Host; at most one Origin and Fetch Metadata field."""
    host = f'127.0.0.1:{port}'
    hosts = headers.get_all('Host', [])
    origins = headers.get_all('Origin', [])
    sites = headers.get_all('Sec-Fetch-Site', [])
    if hosts != [host] or len(origins)>1 or len(sites)>1:
        return False
    if post and origins != ['http://'+host]:
        return False
    if origins and origins != ['http://'+host]:
        return False
    if sites and sites[0] not in ('same-origin','none'):
        return False
    return True


def body_length(headers, limit):
    lengths = headers.get_all('Content-Length', [])
    types = headers.get_all('Content-Type', [])
    if (len(lengths)!=1 or types!=['application/json']
            or headers.get_all('Transfer-Encoding', [])
            or headers.get_all('Content-Encoding', [])
            or headers.get_all('Expect', [])):
        raise ValueError('invalid JSON body framing')
    raw = lengths[0]
    if not re.fullmatch(r'[0-9]{1,8}',raw):
        raise ValueError('invalid content length')
    n = int(raw)
    if not 1<=n<=limit:
        raise ValueError('body byte budget exceeded')
    return n


def _unique(pairs):
    obj={}
    for key,value in pairs:
        if key in obj:
            raise ValueError('duplicate JSON key')
        obj[key]=value
    return obj


def _constant(value):
    raise ValueError('nonfinite JSON constant')


def _float(value):
    number=float(value)
    if not math.isfinite(number):
        raise ValueError('nonfinite JSON number')
    return number


def _integer(value):
    if len(value.lstrip('-'))>MAX_INTEGER_DIGITS:
        raise ValueError('integer digit budget exceeded')
    return int(value)


def decode_request(raw, limit):
    """UTF-8 JSON with bounded depth, nodes and finite numeric values."""
    if not isinstance(raw,bytes) or not 1<=len(raw)<=limit:
        raise ValueError('body byte budget exceeded')
    value=json.loads(raw.decode('utf-8'),object_pairs_hook=_unique,
                     parse_constant=_constant,parse_float=_float,parse_int=_integer)
    # Iterative validation, including object keys and escaped Unicode.
    pending=[(value,1)]
    visited=0
    while pending:
        item,depth=pending.pop()
        visited+=1
        if depth>MAX_DEPTH or visited+len(pending)>MAX_NODES:
            raise ValueError('JSON structure budget exceeded')
        if isinstance(item,str):
            item.encode('utf-8')  # reject unpaired escaped surrogate code points
        elif isinstance(item,dict):
            if visited+len(pending)+2*len(item)>MAX_NODES:
                raise ValueError('JSON node budget exceeded')
            for key,child in item.items():
                pending.append((key,depth+1))
                pending.append((child,depth+1))
        elif isinstance(item,list):
            if visited+len(pending)+len(item)>MAX_NODES:
                raise ValueError('JSON node budget exceeded')
            pending.extend((child,depth+1) for child in item)
    return value

"""Bounded-memory, resumable composite midpoint quadrature."""
import math
import json
import secrets
import sys
import time
from contextlib import closing
from omega_cpu_policy import check_admission, AdmissionPaused, HOST_RESERVE, MIB
from omega_genesis import _hash, _id
from omega_workbench import canonical

POLICY='titan_streaming_quadrature_v1'
LIMIT=8
MAX_STEPS=10_000_000
MAX_CHUNK=8192

def _num(x,limit):
    if type(x) not in (int,float) or not -limit<=x<=limit:
        raise ValueError('invalid numeric input')
    return float(x)

def preview(spec):
    if not isinstance(spec,dict) or set(spec)!={'coefficients','lower','upper','steps'}:
        raise ValueError('invalid integration specification')
    c=spec['coefficients']
    if not isinstance(c,list) or not 1<=len(c)<=6:
        raise ValueError('polynomial degree must be 0–5')
    c=[_num(x,1e6) for x in c]
    a,b=_num(spec['lower'],100),_num(spec['upper'],100)
    n=spec['steps']
    if not a<b or type(n) is not int or not 1<=n<=MAX_STEPS or (b-a)/n==0:
        raise ValueError('invalid interval or sample count')
    q=dict(coefficients=c,lower=a,upper=b,steps=n)
    body=dict(schema=1,policy=POLICY,spec=q,runtime=list(sys.version_info[:3]))
    # Stable analytic reference for polynomial integral, no difference of near-equal powers.
    d=b-a
    reference=math.fsum(c[k]*d*math.fsum(b**(k-j)*a**j for j in range(k+1))/(k+1)
                        for k in range(len(c)))
    return dict(**body,spec_sha256=_hash(body),analytic_reference=reference,
                max_chunk=MAX_CHUNK,auxiliary_memory='constant_numeric_state',
                executed=False,peak_memory_measured=False)

def _seal(body):
    body=dict(body);body.pop('sha256',None)
    return dict(**body,sha256=_hash(body))

def _validate(c):
    if not isinstance(c,dict) or set(c)!={'schema','id','configuration','spec_sha256','cursor','sum','correction','sha256'}:
        raise ValueError('checkpoint schema')
    if _seal(c)['sha256']!=c['sha256'] or type(c['schema']) is not int or c['schema']!=1:
        raise ValueError('checkpoint checksum')
    _id(c['id']);_id(c['spec_sha256'])
    cfg=c['configuration']
    if not isinstance(cfg,dict) or set(cfg)!={'schema','policy','spec','runtime'}:
        raise ValueError('configuration schema')
    p=preview(cfg['spec'])
    rt=cfg['runtime']
    if not isinstance(rt,list) or len(rt)!=3 or any(type(x) is not int or not 0<=x<=1000 for x in rt):
        raise ValueError('runtime metadata')
    expected={k:p[k] for k in cfg};expected['runtime']=rt
    if canonical(expected)!=canonical(cfg) or _hash(cfg)!=c['spec_sha256']:
        raise ValueError('configuration checksum')
    i=c['cursor']
    if type(i) is not int or not 0<=i<=p['spec']['steps']:
        raise ValueError('invalid cursor')
    for k in ('sum','correction'):
        _num(c[k],1e26)
        if i==0 and c[k]!=0:raise ValueError('invalid initial accumulator')
    return p

def _read(key,raw):
    _id(key)
    if not isinstance(raw,str) or len(raw.encode())>8192:
        raise ValueError('checkpoint storage limit')
    c=json.loads(raw);_validate(c)
    if c['id']!=key or canonical(c)!=raw:raise ValueError('checkpoint identity')
    return c

def audit_scalable(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='omega_titan_scalable'").fetchone():return 0
    rows=db.execute('SELECT id,payload FROM omega_titan_scalable LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('scalable registry limit')
    for key,raw in rows:_read(key,raw)
    return len(rows)

def _summary(c):
    p=_validate(c);n=p['spec']['steps'];complete=c['cursor']==n
    estimate=(c['sum']+c['correction'])*(p['spec']['upper']-p['spec']['lower'])/n if complete else None
    return dict(id=c['id'],sha256=c['sha256'],spec=p['spec'],completed=c['cursor'],total=n,
                complete=complete,estimate=estimate,analytic_reference=p['analytic_reference'],
                absolute_error=abs(estimate-p['analytic_reference']) if complete else None,
                runtime_compatible=c['configuration']['runtime']==list(sys.version_info[:3]),
                peak_memory_measured=False,scientific_validity_proven=False)

def chunk_size(state):
    check_admission(state)
    free=state.get('hardware',{}).get('available_bytes')
    if type(free) is int and free<HOST_RESERVE:raise AdmissionPaused('host memory pressure')
    if type(free) is not int:return 128
    target={'eco':256,'balanced':1024,'performance':4096,'workstation':MAX_CHUNK}.get(state.get('profile'),128)
    if free<1024*MIB:target=min(target,256)
    elif free<2048*MIB:target=min(target,1024)
    return target

def _advance(c,count):
    q=c['configuration']['spec'];a,b,n=q['lower'],q['upper'],q['steps']
    h=(b-a)/n;s,e=c['sum'],c['correction'];end=min(n,c['cursor']+count)
    # Neumaier compensation per sample, independent of chunk boundaries.
    for i in range(c['cursor'],end):
        x=a+(i+0.5)*h
        y=0.
        for coef in reversed(q['coefficients']):y=y*x+coef
        t=s+y
        e+=(s-t)+y if abs(s)>=abs(y) else (y-t)+s
        s=t
    return _seal(dict(c,cursor=end,sum=s,correction=e))

class ScalableStore:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_titan_scalable (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    def start(self,spec,spec_sha256,confirm):
        if confirm is not True:raise ValueError('explicit creation required')
        p=preview(spec)
        if p['spec_sha256']!=spec_sha256:raise ValueError('changed specification')
        c=_seal(dict(schema=1,id=secrets.token_hex(32),configuration={k:p[k] for k in ('schema','policy','spec','runtime')},
                     spec_sha256=spec_sha256,cursor=0,sum=0.,correction=0.))
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            if audit_scalable(db)>=LIMIT:raise ValueError('scalable registry full')
            db.execute('INSERT INTO omega_titan_scalable VALUES (?,?)',(c['id'],canonical(c)))
        return _summary(c)
    def get(self,key):
        _id(key)
        with closing(self.store.connect()) as db:
            row=db.execute('SELECT payload FROM omega_titan_scalable WHERE id=?',(key,)).fetchone()
        if row is None:raise ValueError('checkpoint not found')
        return _read(key,row[0])
    def history(self):
        with closing(self.store.connect()) as db:
            db.execute('BEGIN');audit_scalable(db)
            rows=db.execute('SELECT id,payload FROM omega_titan_scalable ORDER BY id').fetchall()
        return dict(records=[_summary(_read(k,v)) for k,v in rows],capacity=LIMIT)
    def run(self,tuner,key,expected_sha256,max_chunks,max_seconds,confirm,*,clock=time.monotonic):
        if confirm is not True or type(max_chunks) is not int or not 1<=max_chunks<=64 or type(max_seconds) not in (int,float) or not 0<max_seconds<=10:
            raise ValueError('explicit bounded invocation required')
        c=self.get(key)
        if c['sha256']!=expected_sha256:raise ValueError('stale checkpoint')
        if c['configuration']['runtime']!=list(sys.version_info[:3]):raise ValueError('runtime changed')
        begin=clock();applied=0;start=c['cursor'];reason='chunk_budget'
        for _ in range(max_chunks):
            if c['cursor']==c['configuration']['spec']['steps']:reason='complete';break
            if clock()-begin>=max_seconds:reason='time_budget';break
            try:
                size=chunk_size(tuner.snapshot())
                nxt=_advance(c,size)
                chunk_size(tuner.snapshot())
            except AdmissionPaused:reason='resource_pressure';break
            if clock()-begin>=max_seconds:reason='time_budget';break
            with closing(self.store.connect()) as db,db:
                db.execute('BEGIN IMMEDIATE')
                if db.execute('UPDATE omega_titan_scalable SET payload=? WHERE id=? AND payload=?',
                              (canonical(nxt),key,canonical(c))).rowcount!=1:
                    raise ValueError('checkpoint changed concurrently')
            c=nxt;applied+=1
        if c['cursor']==c['configuration']['spec']['steps']:reason='complete'
        return dict(report=_summary(c),chunks_committed=applied,samples_committed=c['cursor']-start,
                    reason=reason,durable=True,automatic_background=False)
    def remove(self,key,expected_sha256,confirm):
        if confirm is not True:raise ValueError('explicit removal required')
        c=self.get(key)
        if c['sha256']!=expected_sha256:raise ValueError('stale checkpoint')
        with closing(self.store.connect()) as db,db:
            if db.execute('DELETE FROM omega_titan_scalable WHERE id=? AND payload=?',(key,canonical(c))).rowcount!=1:
                raise ValueError('checkpoint changed concurrently')
        return dict(removed=key,backups_removed=False)

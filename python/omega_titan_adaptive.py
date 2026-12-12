"""Explicit matrix tuning with durable, hardware-bound measured recommendations."""
import json
import math
import platform
import statistics
import sys
from contextlib import closing
from omega_genesis import _hash,_id
from omega_workbench import canonical
from omega_titan_parallel import _inputs,preview as matrix_preview,run as matrix_run
from omega_cpu_policy import AdmissionPaused

POLICY='titan_measured_matrix_policy_v1'
LIMIT=32
SAMPLES=3
ADVANTAGE=.85

def _candidate(left,right,workers,block):
    return _inputs(dict(left=left,right=right,workers=workers,block_rows=block,repeats=1,compare=False))

def _hardware(state):
    h=state.get('hardware',{})
    # Scope to the observed machine context; not a claim of hardware attestation.
    return dict(system=platform.system(),machine=platform.machine(),python=list(sys.version_info[:3]),
                processor=platform.processor(),effective_cpus=h.get('effective_cpus'),
                total_bytes=h.get('total_bytes'),profile=state.get('profile','unknown'),
                energy_mode=state.get('energy',{}).get('mode','unknown'))

def _prepare(spec,state):
    if not isinstance(spec,dict) or set(spec)!={'left','right','max_workers'}:
        raise ValueError('invalid adaptive matrix specification')
    w=spec['max_workers']
    if type(w) is not int or not 1<=w<=4:raise ValueError('adaptive worker ceiling 1–4')
    q=_candidate(spec['left'],spec['right'],1,1)
    a,b=q['left'],q['right'];r=len(a)
    choices=[(1,min(8,r)),(1,min(32,r))]
    for n in (2,4):
        if n<=w and r>=n:choices.append((n,min(8,max(1,r//n))))
    candidates=[]
    for workers,block in dict.fromkeys(choices):
        s=_candidate(a,b,workers,block);p=matrix_preview(s,state)
        if p['admissible']:
            candidates.append(dict(workers=workers,block_rows=block,execution_sha256=p['execution_sha256']))
    fingerprint=_hardware(state)
    body=dict(policy=POLICY,problem_sha256=_hash(dict(left=a,right=b)),hardware=fingerprint,
              max_workers=w,candidates=candidates)
    return q,dict(**body,key=_hash(dict(policy=POLICY,problem=body['problem_sha256'],hardware=fingerprint)),
                  approval_sha256=_hash(body),admissible=bool(candidates),executed=False)

def _validate(key,raw):
    _id(key)
    if not isinstance(raw,str) or len(raw.encode())>8192:raise ValueError('adaptive record size')
    r=json.loads(raw)
    if not isinstance(r,dict) or set(r)!={'policy','key','approval_sha256','problem_sha256','hardware','trials','result_sha256','sha256'}:
        raise ValueError('adaptive record schema')
    body=dict(r);digest=body.pop('sha256')
    if r['policy']!=POLICY or key!=r['key'] or _hash(body)!=digest or canonical(r)!=raw:raise ValueError('adaptive record integrity')
    for k in ('approval_sha256','problem_sha256','result_sha256'):_id(r[k])
    if _hash(dict(policy=POLICY,problem=r['problem_sha256'],hardware=r['hardware']))!=key:raise ValueError('adaptive context mismatch')
    trials=r['trials']
    if not isinstance(trials,list) or not 1<=len(trials)<=4:raise ValueError('invalid trials')
    seen=set()
    for t in trials:
        if not isinstance(t,dict) or set(t)!={'workers','block_rows','seconds'}:raise ValueError('trial schema')
        w,b=t['workers'],t['block_rows'];s=t['seconds']
        if type(w) is not int or w not in (1,2,4) or type(b) is not int or not 1<=b<=32 or (w,b) in seen:
            raise ValueError('invalid trial configuration')
        if not isinstance(s,list) or len(s)!=SAMPLES or any(type(x) not in (int,float) or not math.isfinite(x) or x<=0 for x in s):
            raise ValueError('invalid timings')
        seen.add((w,b))
    if not any(t['workers']==1 for t in trials):raise ValueError('missing serial baseline')
    return r

def audit_adaptive(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='omega_titan_adaptive'").fetchone():return 0
    rows=db.execute('SELECT key,payload FROM omega_titan_adaptive LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('adaptive retention exceeded')
    for key,raw in rows:_validate(key,raw)
    return len(rows)

def _select(record,candidates):
    allowed={(c['workers'],c['block_rows']) for c in candidates}
    trials=[t for t in record['trials'] if (t['workers'],t['block_rows']) in allowed]
    if not trials:return None
    def med(t):return statistics.median(t['seconds'])
    serial=[t for t in trials if t['workers']==1]
    if not serial:return None
    base=min(serial,key=med);best=min(trials,key=med)
    # Require margin against both noise and process overhead.
    if best['workers']>1 and med(best)>=ADVANTAGE*med(base):best=base
    return dict(workers=best['workers'],block_rows=best['block_rows'],
                median_seconds=med(best),serial_median_seconds=med(base),
                measured_speedup=med(base)/med(best),samples=SAMPLES)

class AdaptiveMatrix:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_titan_adaptive (key TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    def _get(self,key):
        with closing(self.store.connect()) as db:
            row=db.execute('SELECT payload FROM omega_titan_adaptive WHERE key=?',(key,)).fetchone()
        return None if row is None else _validate(key,row[0])
    def prepare(self,spec,state):
        _,p=_prepare(spec,state);r=self._get(p['key'])
        selected=_select(r,p['candidates']) if r else None
        return dict(**p,recommendation=selected,measured_history=selected is not None,
                    energy_measured=False,peak_memory_measured=False)
    def benchmark(self,tuner,spec,approval_sha256,confirm,*,executor=matrix_run):
        if confirm is not True:raise ValueError('explicit benchmark authorization required')
        q,p=_prepare(spec,tuner.snapshot())
        if p['approval_sha256']!=approval_sha256 or not p['admissible']:raise ValueError('changed or inadmissible benchmark')
        candidates=p['candidates']
        trials=[dict(workers=c['workers'],block_rows=c['block_rows'],seconds=[]) for c in candidates]
        reference=None
        for i in range(SAMPLES):
            order=range(len(candidates)) if i%2==0 else reversed(range(len(candidates)))
            for j in order:
                c=candidates[j];_,current=_prepare(spec,tuner.snapshot())
                if current['approval_sha256']!=approval_sha256:raise AdmissionPaused('benchmark context changed')
                s=_candidate(q['left'],q['right'],c['workers'],c['block_rows'])
                out=executor(tuner,s,c['execution_sha256'],True)
                values=out['values'];digest=_hash(values)
                if out.get('full_reference_match') is not True or out.get('result_sha256')!=digest:
                    raise ValueError('unverified benchmark result')
                if reference is not None and reference!=digest:raise ValueError('candidate result mismatch')
                reference=digest
                sec=out['median_seconds']
                if type(sec) not in (int,float) or not math.isfinite(sec) or sec<=0:raise ValueError('invalid benchmark time')
                trials[j]['seconds'].append(sec)
        _,current=_prepare(spec,tuner.snapshot())
        if current['approval_sha256']!=approval_sha256:raise AdmissionPaused('benchmark context changed')
        r=dict(policy=POLICY,key=p['key'],approval_sha256=approval_sha256,problem_sha256=p['problem_sha256'],
               hardware=p['hardware'],trials=trials,result_sha256=reference)
        r['sha256']=_hash(r);raw=canonical(r);_validate(p['key'],raw)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            n=audit_adaptive(db)
            if n>=LIMIT and not db.execute('SELECT 1 FROM omega_titan_adaptive WHERE key=?',(p['key'],)).fetchone():
                raise ValueError('adaptive registry full; clear explicitly')
            db.execute('INSERT INTO omega_titan_adaptive VALUES (?,?) ON CONFLICT(key) DO UPDATE SET payload=excluded.payload',(p['key'],raw))
        return dict(record=r,recommendation=_select(r,candidates),persisted=True,
                    timing_scope='matrix_compute_plus_full_reference_wall_time',
                    energy_measured=False,peak_memory_measured=False)
    def run(self,tuner,spec,approval_sha256,confirm):
        if confirm is not True:raise ValueError('explicit execution required')
        q,p=_prepare(spec,tuner.snapshot())
        if p['approval_sha256']!=approval_sha256 or not p['admissible']:raise ValueError('changed or inadmissible execution')
        r=self._get(p['key']);selected=_select(r,p['candidates']) if r else None
        if selected is None:raise ValueError('benchmark required before adaptive execution')
        c=next(c for c in p['candidates'] if (c['workers'],c['block_rows'])==(selected['workers'],selected['block_rows']))
        s=_candidate(q['left'],q['right'],c['workers'],c['block_rows'])
        out=matrix_run(tuner,s,c['execution_sha256'],True)
        if out['result_sha256']!=r['result_sha256']:raise ValueError('result differs from measured reference')
        return dict(report=out,recommendation=selected,benchmark_sha256=r['sha256'],
                    automatic_retry=False,energy_measured=False)
    def clear(self,confirm):
        if confirm is not True:raise ValueError('explicit clearing required')
        with closing(self.store.connect()) as db,db:
            count=db.execute('DELETE FROM omega_titan_adaptive').rowcount
        return dict(removed=count,backups_removed=False)

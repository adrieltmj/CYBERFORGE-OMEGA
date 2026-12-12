"""Consent-bound native row-block execution; Android never spawns Python workers."""
import hashlib
import json
import math
import os
import subprocess
import time
from omega_cpu_policy import check_admission,AdmissionPaused
from omega_high_compute import _matrix,_reference_product
from omega_genesis import _hash
from omega_workbench import canonical

MIB=1024**2
MAX_BINARY=64*MIB
POLICY='hypercore_native_threads_v1'

def _normalize(spec):
    if not isinstance(spec,dict) or set(spec)!={'left','right','workers'}:raise ValueError('invalid thread specification')
    if len(canonical(spec).encode())>44000:raise ValueError('matrix input byte budget')
    a,b=_matrix(spec['left'],128,128),_matrix(spec['right'],128,128)
    r,k,c=len(a),len(a[0]),len(b[0])
    w=spec['workers']
    if k!=len(b) or r*k+k*c>2048 or r*c>1024:raise ValueError('matrix budget exceeded')
    if type(w) is not int or not 1<=w<=8:raise ValueError('invalid native thread count')
    return dict(left=a,right=b,workers=w)

def _binary():
    # Resolve dynamically: Android bootstrap replaces omega_bridge.native_path.
    from omega_bridge import native_path
    return native_path()

def _fingerprint(path):
    if not path.is_file() or path.is_symlink() or not os.access(path,os.X_OK):raise ValueError('native executable unavailable')
    size=path.stat().st_size
    if not 0<size<=MAX_BINARY:raise ValueError('native executable size budget')
    h=hashlib.sha256();count=0
    with path.open('rb') as f:
        for part in iter(lambda:f.read(65536),b''):
            count+=len(part)
            if count>MAX_BINARY:raise ValueError('native executable grew')
            h.update(part)
    if count!=size:raise ValueError('native executable changed')
    return h.hexdigest()

def thread_limit(state):
    check_admission(state)
    h=state.get('hardware',{})
    free=h.get('available_bytes');cores=h.get('effective_cpus')
    if type(free) is not int or free<512*MIB or type(cores) is not int or cores<1:
        raise AdmissionPaused('native resource budget unavailable')
    # Reserve 512 MiB for host and a conservative 64 MiB per native worker.
    mem=(free-512*MIB)//(64*MIB)
    if mem<1:raise AdmissionPaused('native worker memory reserve unavailable')
    cpu=max(1,cores-1)
    mobile=state.get('mobile_runtime')
    if mobile is not None:
        cap={'eco':1,'balanced':2,'performance':3,'workstation':4}.get(state.get('profile'),1)
        signals=mobile.get('signals',{})
        if (signals.get('thermal_status') not in (0,1) or signals.get('power_save') is not False
            or signals.get('low_memory') is not False):cap=1
    else:cap=state['limits']['workers']
    return min(8,mem,cpu,cap)

def preview(spec,state,*,path=None):
    q=_normalize(spec);r,k,c=len(q['left']),len(q['right']),len(q['right'][0])
    reasons=[];limit=0;digest=None
    try:limit=thread_limit(state)
    except AdmissionPaused:reasons.append('resource_pressure')
    requested=q['workers']
    if requested>min(r,limit):reasons.append('worker_limit')
    if not reasons:
        try:digest=_fingerprint(_binary() if path is None else path)
        except (OSError,ValueError):reasons.append('native_executable_unavailable')
    body=dict(schema=1,policy=POLICY,input_sha256=_hash(q),shape=[r,k,c],
              workers_requested=requested,binary_sha256=digest)
    return dict(**body,execution_sha256=_hash(body),native_worker_limit=limit,
                admissible=not reasons,reasons=reasons,executed=False,
                python_processes_spawned=0,peak_memory_measured=False)

def run(tuner,spec,execution_sha256,confirm,*,path=None,runner=subprocess.run):
    if confirm is not True:raise ValueError('explicit native execution consent required')
    q=_normalize(spec);path=_binary() if path is None else path
    p=preview(q,tuner.snapshot(),path=path)
    if not p['admissible']:raise AdmissionPaused('native execution not admitted')
    if p['execution_sha256']!=execution_sha256:raise ValueError('native execution identity changed')
    w=q['workers'];r,k,c=p['shape']
    if thread_limit(tuner.snapshot())<w:raise AdmissionPaused('native worker budget reduced')
    raw=' '.join(repr(x) for matrix in (q['left'],q['right']) for row in matrix for x in row)
    start=time.perf_counter()
    try:
        proc=runner([str(path.resolve()),'matmul-threaded-stdin',str(r),str(k),str(c),str(w)],
                    input=raw,capture_output=True,text=True,encoding='utf-8',check=True,timeout=10)
        if len(proc.stdout)>128*1024:raise ValueError('native output budget')
        result=json.loads(proc.stdout)
    except (OSError,subprocess.SubprocessError,UnicodeError) as exc:
        raise ValueError('native threaded execution failed') from exc
    if thread_limit(tuner.snapshot())<w:raise AdmissionPaused('native worker budget reduced')
    if _fingerprint(path)!=p['binary_sha256']:raise ValueError('native executable changed')
    if (not isinstance(result,dict) or set(result)!={'rows','cols','workers_used','values'}
        or result['rows']!=r or result['cols']!=c or type(result['workers_used']) is not int
        or not 1<=result['workers_used']<=w):raise ValueError('invalid native execution report')
    flat=result['values']
    if not isinstance(flat,list) or len(flat)!=r*c or any(type(x) not in (int,float) or not math.isfinite(x) for x in flat):
        raise ValueError('invalid native values')
    a,b=q['left'],q['right'];ref=_reference_product(a,b);columns=list(zip(*b))
    for i,row in enumerate(a):
        for j,col in enumerate(columns):
            if abs(flat[i*c+j]-ref[i][j])>1e-12*max(1.,math.fsum(abs(x*y) for x,y in zip(row,col))):
                raise ValueError('native numerical verification failed')
    if thread_limit(tuner.snapshot())<w:raise AdmissionPaused('native worker budget reduced')
    return dict(schema=1,policy=POLICY,execution_sha256=execution_sha256,backend='rust_native_threads',
                workers_requested=w,workers_reported=result['workers_used'],values=[flat[i*c:(i+1)*c] for i in range(r)],
                verification='full_python_crosscheck',elapsed_seconds=time.perf_counter()-start,
                timing_scope='wall_time_including_process_and_verification',python_processes_spawned=0,
                automatic_fallback=False,peak_memory_measured=False)

"""Bounded row-block matrix multiplication and honest local CPU comparison."""
import math
import multiprocessing
import statistics
import time
from concurrent.futures import ProcessPoolExecutor
from omega_cpu_policy import check_admission,AdmissionPaused,cpu_capacity,HOST_RESERVE
from omega_genesis import _hash
from omega_high_compute import _matrix
from omega_workbench import canonical

POLICY='titan_row_block_cpu_v1'
MAX_WORKERS=16
MAX_CELLS=2048
MAX_PRODUCTS=262144
_COLUMNS=None

def _inputs(spec):
    if not isinstance(spec,dict) or set(spec)!={'left','right','workers','block_rows','repeats','compare'}:
        raise ValueError('invalid matrix block specification')
    if len(canonical(spec).encode())>44000:raise ValueError('matrix input byte budget')
    a=_matrix(spec['left'],128,128);b=_matrix(spec['right'],128,128)
    r,k,c=len(a),len(a[0]),len(b[0])
    if k!=len(b) or r*k+k*c>4096 or r*c>MAX_CELLS or r*k*c>MAX_PRODUCTS:
        raise ValueError('matrix shape or work budget exceeded')
    w,block,repeats,compare=(spec[x] for x in ('workers','block_rows','repeats','compare'))
    if type(w) is not int or not 1<=w<=MAX_WORKERS or type(block) is not int or not 1<=block<=32 or type(repeats) is not int or not 1<=repeats<=3 or type(compare) is not bool:
        raise ValueError('invalid block settings')
    if not compare and repeats!=1:raise ValueError('repetitions require explicit benchmark')
    q=dict(left=a,right=b,workers=w,block_rows=block,repeats=repeats,compare=compare)
    if len(canonical(q).encode())>44000:raise ValueError('normalized matrix byte budget')
    return q

def _ranges(n,block):
    return [(i,min(n,i+block)) for i in range(0,n,block)]

def _guard(state,workers):
    check_admission(state,workers)
    free=state.get('hardware',{}).get('available_bytes')
    if (type(free) is int and free<HOST_RESERVE) or (workers>1 and type(free) is not int):
        raise AdmissionPaused('matrix memory policy')
    if cpu_capacity()['effective_cpus']<workers:
        raise AdmissionPaused('matrix CPU capacity reduced')

def preview(spec,state):
    q=_inputs(spec);a,b=q['left'],q['right'];r,k,c=len(a),len(b),len(b[0])
    blocks=_ranges(r,q['block_rows']);w=q['workers'];reasons=[]
    try:_guard(state,w)
    except AdmissionPaused:reasons.append('worker_or_memory_budget')
    if w>len(blocks):reasons.append('more_workers_than_blocks')
    # Each worker receives the right matrix once at process initialization.
    # Numeric payload proxy only, excluding Python objects/process overhead.
    payload=8*(r*k+k*c*w+r*c)
    body=dict(schema=1,policy=POLICY,input_sha256=_hash(q),shape=[r,k,c],workers=w,
              blocks=[list(x) for x in blocks],repeats=q['repeats'],compare=q['compare'])
    return dict(**body,execution_sha256=_hash(body),admissible=not reasons,reasons=reasons,
                backend='python_serial_blocks' if w==1 else 'python_spawn_blocks',
                scalar_products=r*k*c,numeric_payload_proxy_bytes=payload,
                executed=False,peak_memory_measured=False,remote_called=False)

def _init_worker(columns):
    global _COLUMNS
    _COLUMNS=columns

def _block(start,rows,columns):
    return start,[[math.fsum(x*y for x,y in zip(row,col)) for col in columns] for row in rows]

def _worker(start,rows):
    return _block(start,rows,_COLUMNS)

def _one(q,guard,pool_factory):
    a,b=q['left'],q['right'];w=q['workers'];cols=tuple(zip(*b))
    blocks=_ranges(len(a),q['block_rows']);values=[]
    guard(w)
    if w==1:
        for start,end in blocks:
            guard(1);offset,result=_block(start,a[start:end],cols)
            if offset!=len(values):raise ValueError('matrix block ordering')
            values.extend(result)
    else:
        try:
            with pool_factory(max_workers=w,mp_context=multiprocessing.get_context('spawn'),
                              initializer=_init_worker,initargs=(cols,)) as pool:
                for i in range(0,len(blocks),w):
                    guard(w);wave=blocks[i:i+w]
                    pending=[pool.submit(_worker,start,a[start:end]) for start,end in wave]
                    for (start,end),f in zip(wave,pending):
                        offset,result=f.result()
                        if offset!=start or offset!=len(values) or len(result)!=end-start:
                            raise ValueError('matrix block shape or ordering')
                        values.extend(result)
                    guard(w)
        except (RuntimeError,OSError) as exc:
            raise ValueError('matrix process execution failed') from exc
    guard(w)
    if len(values)!=len(a) or any(not isinstance(row,list) or len(row)!=len(cols) or any(type(x) not in (float,int) or not math.isfinite(x) for x in row) for row in values):
        raise ValueError('invalid matrix result')
    return values

def _reference(q,guard):
    a,b=q['left'],q['right'];cols=tuple(zip(*b));values=[]
    for row in a:
        guard(1)
        values.append([math.fsum(x*y for x,y in zip(row,col)) for col in cols])
    return values

def _checked(q,guard,pool_factory):
    start=time.perf_counter_ns()
    result=_one(q,guard,pool_factory)
    compute=(time.perf_counter_ns()-start)/1e9
    start=time.perf_counter_ns()
    reference=_reference(q,guard)
    if result!=reference:raise ValueError('full matrix cross-check failed')
    audit=(time.perf_counter_ns()-start)/1e9
    return result,compute,audit

def run(tuner,spec,execution_sha256,confirm,*,pool_factory=ProcessPoolExecutor):
    if confirm is not True:raise ValueError('explicit matrix execution authorization required')
    q=_inputs(spec);p=preview(q,tuner.snapshot())
    if p['execution_sha256']!=execution_sha256:raise ValueError('matrix execution specification changed')
    if not p['admissible']:raise AdmissionPaused('matrix plan no longer admitted')
    guard=lambda w:_guard(tuner.snapshot(),w)
    measured=[];baseline=[];verification=[];values=None
    # Alternate trial order to reduce fixed-order bias. The baseline uses the
    # same blocked algorithm with one worker and full cross-check.
    serial=dict(q,workers=1)
    for i in range(q['repeats']):
        if q['compare'] and i%2==0:
            reference,sec,audit=_checked(serial,guard,pool_factory)
            baseline.append(sec+audit)
        result,sec,audit=_checked(q,guard,pool_factory)
        measured.append(sec+audit);verification.append(audit)
        if values is not None and result!=values:raise ValueError('nonreproducible matrix result')
        values=result
        if q['compare'] and i%2==1:
            reference,sec,audit=_checked(serial,guard,pool_factory)
            baseline.append(sec+audit)
        if q['compare'] and reference!=values:raise ValueError('serial comparison mismatch')
    median=statistics.median(measured);base=statistics.median(baseline) if baseline else None
    report=dict(schema=1,policy=POLICY,execution_sha256=execution_sha256,backend=p['backend'],
                workers=q['workers'],shape=p['shape'],blocks=len(p['blocks']),
                values=values,result_sha256=_hash(values),full_reference_match=True,
                elapsed_seconds=measured,verification_seconds=verification,
                median_seconds=median,serial_seconds=baseline,serial_median_seconds=base,
                observed_speedup=base/median if base is not None and median>0 else None,
                timing_scope='wall_time_including_pool_lifecycle_and_full_reference',
                independent_algorithm_verified=False,peak_memory_measured=False,
                automatic_retry=False,remote_called=False,persisted=False)
    # Entire report must remain inside the existing JSON envelope budget.
    report['sha256']=_hash(report)
    return report

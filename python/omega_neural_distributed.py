"""Synchronous local process data parallelism over durable Transformer batches."""
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from omega_neural_checkpoint import validate,summary,MAX_SLICE
from omega_neural_transformer import Transformer
from omega_cpu_policy import check_admission,AdmissionPaused
from omega_genesis import _hash

POLICY='local_synchronous_gradient_v1'
MAX_WORKERS=8

def preview(c,state,workers,max_steps):
    p=validate(c)
    if type(workers) is not int or not 1<=workers<=MAX_WORKERS or type(max_steps) is not int or not 1<=max_steps<=MAX_SLICE:
        raise ValueError('invalid worker or slice count')
    cap=min(MAX_WORKERS,p['accumulation'],state['limits']['workers'])
    # Existing worker budget already reserves memory per process. Unknown RAM
    # cannot authorize additional processes even with a malformed high cap.
    free=state.get('hardware',{}).get('available_bytes')
    if type(free) is not int:cap=min(cap,1)
    paused=False
    try:check_admission(state,workers)
    except AdmissionPaused:paused=True
    s=summary(c)
    body=dict(schema=1,policy=POLICY,job_id=c['job_id'],checkpoint_sha256=c['sha256'],
              workers=workers,max_steps=max_steps)
    return dict(**body,execution_sha256=_hash(body),worker_cap=cap,
                admissible=not paused and workers<=cap and not s['complete'] and s['runtime_compatible'],
                planned_steps=min(max_steps,s['total_steps']-s['steps']),
                accumulation=p['accumulation'],executed=False,
                backend='serial_cpu' if workers==1 else 'local_spawn_processes',
                remote_called=False,gpu_training=False,peak_memory_measured=False)

def _gradient(config,weights,row):
    # Fixed worker entry point, no arbitrary callable or filesystem payload.
    m=Transformer(config);m.weights=weights[:]
    return m.graph(row['tokens'],row['target'])

def _parallel_batch(pool,m,rows,workers,guard):
    # Submit at most workers tasks per wave; retain input order even if a
    # later task finishes first. A failed wave never commits a partial batch.
    for start in range(0,len(rows),workers):
        guard()
        futures=[pool.submit(_gradient,m.config,m.weights,row) for row in rows[start:start+workers]]
        try:
            for f in futures:yield f.result()
        except (RuntimeError,OSError) as exc:
            raise ValueError('local gradient worker failed; reload checkpoint') from exc
        guard()

def run(store,tuner,key,expected_sha256,workers,max_steps,execution_sha256,confirm):
    if confirm is not True:raise ValueError('explicit parallel training authorization required')
    c=store.get(key)
    if c['sha256']!=expected_sha256:raise ValueError('stale checkpoint; reload')
    p=preview(c,tuner.snapshot(),workers,max_steps)
    if p['execution_sha256']!=execution_sha256:raise ValueError('parallel execution configuration changed')
    if not p['admissible']:raise AdmissionPaused('parallel training not admitted')
    def guard():
        state=tuner.snapshot()
        check_admission(state,workers)
        if workers>1 and type(state.get('hardware',{}).get('available_bytes')) is not int:
            raise AdmissionPaused('parallel memory budget unknown')
    guard()
    kwargs=dict(admission_guard=guard)
    if workers==1:
        result=store.run(tuner,key,expected_sha256,max_steps,True,**kwargs)
    else:
        try:
            with ProcessPoolExecutor(max_workers=workers,mp_context=multiprocessing.get_context('spawn')) as pool:
                result=store.run(tuner,key,expected_sha256,max_steps,True,
                                 batch_gradients=lambda m,rows:_parallel_batch(pool,m,rows,workers,guard),**kwargs)
        except (RuntimeError,OSError) as exc:
            raise ValueError('local process runtime unavailable; reload checkpoint') from exc
    return dict(**result,policy=POLICY,worker_limit=workers,backend=p['backend'],
                execution_sha256=execution_sha256,ordered_gradient_reduction=True,
                automatic_retry=False,gpu_training=False,remote_training=False,
                limitation='Synchronous single-host data parallelism; no speedup or peak memory measurement, no remote cluster or GPU execution. Earlier committed batches remain saved on failure.')

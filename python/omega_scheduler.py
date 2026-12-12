"""Opt-in bounded process scheduling for registered scientific operations."""
import hashlib
import os
from contextlib import ExitStack, nullcontext
from omega_atlas import analyze_plan
from omega_cpu_policy import cpu_capacity
from omega_exchange import resolve_reference
from omega_operations import OPERATIONS, bind_parameters
from omega_resources import MAX_CREDITS, CREDITS, enforce_budget
from omega_workbench import VERSION, canonical, validate_plan

MAX_WORKERS=4
ELASTIC_WORKERS=16
MAX_BATCH_CREDITS=24
# Only reviewed pure CPU operations. Native subprocesses, internal thread pools,
# and observer-driven operations remain serial barriers in the parent.
PARALLEL_SAFE=frozenset({
    'describe','dot','polynomial','metrics','exact_polynomial','linear_system',
    'bootstrap_mean','polynomial_derivatives','polynomial_integral','polynomial_root',
    'least_squares_qr','tridiagonal_solve','sparse_matvec','sparse_cg',
    'signal_generate','signal_convolve','fir_lowpass','rational_polynomial',
    'rational_interpolate','rational_linear_system','decimal_sqrt',
    'gravity_nbody','heat_volume','coupled_oscillators',
    'box_least_squares','resource_allocate',
    # Model search remains a serial barrier (aggregate candidate work).
})


def _worker_count(requested):
    if type(requested) is not int or not 1<=requested<=ELASTIC_WORKERS:
        raise ValueError('invalid worker count')
    return min(requested,cpu_capacity()['effective_cpus'])


def _schedule(plan,workers,batch_credit_limit=MAX_BATCH_CREDITS):
    graph=analyze_plan(plan)
    items={b['id']:b for b in plan}
    # Longest remaining dependency path, weighted by fixed admission credits.
    # These are deterministic priorities, not predictions of execution time.
    downstream={key:[] for key in items}
    for node in graph['nodes']:
        for dep in node['depends_on']:
            downstream[dep].append(node['id'])
    priority={}
    for key in reversed(list(items)):
        priority[key]=CREDITS[items[key]['operation']]+max((priority[d] for d in downstream[key]),default=0)

    batches=[]
    for stage in graph['stages']:
        group=[];credits=0
        def flush():
            nonlocal group,credits
            if group:
                batches.append(dict(ids=group,mode='process' if len(group)>1 else 'serial',credits=credits))
                group=[];credits=0
        # Reorder only contiguous reviewed CPU work within each dependency stage.
        # Native/GPU/observer operations remain fixed serial barriers.
        ordered=[];segment=[]
        for key in stage:
            if items[key]['operation'] in PARALLEL_SAFE:
                segment.append(key)
            else:
                ordered.extend(sorted(segment,key=lambda k:-priority[k]))
                segment=[]
                ordered.append(key)
        ordered.extend(sorted(segment,key=lambda k:-priority[k]))
        for key in ordered:
            op=items[key]['operation'];cost=CREDITS[op]
            if op not in PARALLEL_SAFE:
                flush();batches.append(dict(ids=[key],mode='serial',credits=cost));continue
            if len(group)>=workers or credits+cost>batch_credit_limit: flush()
            group.append(key);credits+=cost
        flush()
    return batches


def preview_schedule(plan,workers=4,budget=MAX_CREDITS,*,worker_cap=MAX_WORKERS,batch_credit_limit=MAX_BATCH_CREDITS):
    if type(worker_cap) is not int or not 1<=worker_cap<=ELASTIC_WORKERS or type(workers) is not int or not 1<=workers<=worker_cap:
        raise ValueError('invalid worker count')
    if type(batch_credit_limit) is not int or not MAX_BATCH_CREDITS<=batch_credit_limit<=MAX_CREDITS:
        raise ValueError('invalid batch credit limit')
    plan=validate_plan(plan)
    enforce_budget(plan,budget)
    effective=_worker_count(workers)
    batches=_schedule(plan,effective,batch_credit_limit)
    return dict(schema=1,policy='bounded_process_batches_v2',workers_requested=workers,
                worker_limit=effective,batch_credit_limit=batch_credit_limit,
                credits=sum(CREDITS[b['operation']] for b in plan),batches=batches,
                parallel_batches=sum(b['mode']=='process' for b in batches))


def _execute(operation,params):
    # Top-level picklable worker entry point. Only the fixed registry is callable.
    try:
        bind_parameters(operation,params)
        result=OPERATIONS[operation][1](**params)
        canonical(result)
        return dict(status='ok',result=result)
    except (ValueError,TypeError,ArithmeticError):
        return dict(status='error',error='invalid parameters or numeric budget')


def run_parallel_plan(plan,workers=4,*,budget=MAX_CREDITS,events=None,worker_cap=MAX_WORKERS,batch_credit_limit=MAX_BATCH_CREDITS,admission_guard=None,expected_schedule=None,batch_guard=None):
    """Explicit parallel execution, preserving the original report schema and order.

    The scheduler emits operation-level events in the parent. No worker can
    write to SQLite. Infrastructure failures abort without a partial report.
    """
    plan=validate_plan(plan)
    schedule=preview_schedule(plan,workers,budget,worker_cap=worker_cap,batch_credit_limit=batch_credit_limit)
    if expected_schedule is not None and canonical(schedule)!=canonical(expected_schedule):
        raise ValueError('approved parallel schedule changed')
    indexed={b['id']:(i,b) for i,b in enumerate(plan,1)}
    prior={};records={};pool=None
    pool_width=max((len(b['ids']) for b in schedule['batches'] if b['mode']=='process'),default=0)
    context=events.plan('direct',len(plan)) if events is not None else nullcontext(None)
    try:
        with context as run, ExitStack() as stack:
            for batch in schedule['batches']:
                reserved_workers=pool_width if pool is not None or batch['mode']=='process' else 1
                if admission_guard is not None:
                    admission_guard(reserved_workers)
                if batch_guard is not None:
                    batch_guard(batch['credits'])
                pending=[]
                for key in batch['ids']:
                    index,item=indexed[key];op=item['operation'];module=OPERATIONS[op][0]
                    if events is not None: events.operation(run,index,module,op)
                    try:
                        params={}
                        for name,value in item['parameters'].items():
                            if isinstance(value,dict) and '$ref' in value:
                                source_index,source=indexed[value['$ref']]
                                shape=value.get('kind','scalar');source_module=OPERATIONS[source['operation']][0]
                                try:
                                    resolved=resolve_reference(value,prior)
                                except (ValueError,TypeError,ArithmeticError):
                                    if events is not None: events.transfer(run,source_index,source_module,index,module,shape,'error',0)
                                    raise
                                if events is not None:
                                    count=1 if shape=='scalar' else len(resolved) if shape=='vector' else sum(map(len,resolved))
                                    events.transfer(run,source_index,source_module,index,module,shape,'ok',count)
                                value=resolved
                            params[name]=value
                        pending.append((key,index,module,op,params))
                    except (ValueError,TypeError,ArithmeticError):
                        records[key]=dict(id=key,module=module,status='error',error='invalid parameters or numeric budget')
                        if events is not None: events.operation(run,index,module,op,'error')
                if batch['mode']=='process' and len(pending)>1:
                    if pool is None:
                        import multiprocessing
                        from concurrent.futures import ProcessPoolExecutor
                        pool=stack.enter_context(ProcessPoolExecutor(max_workers=pool_width,mp_context=multiprocessing.get_context('spawn')))
                    futures=[pool.submit(_execute,op,params) for _,_,_,op,params in pending]
                    computed=[f.result() for f in futures]
                else:
                    computed=[_execute(op,params) for _,_,_,op,params in pending]
                if admission_guard is not None:
                    admission_guard(pool_width if pool is not None else 1)
                if batch_guard is not None:
                    batch_guard(batch['credits'])
                for (key,index,module,op,_),record in zip(pending,computed):
                    if record['status']=='ok': prior[key]=record['result']
                    records[key]=dict(id=key,module=module,**record)
                    if events is not None: events.operation(run,index,module,op,record['status'])
            if admission_guard is not None:
                admission_guard(pool_width if pool is not None else 1)
            results=[records[b['id']] for b in plan]
            report=dict(version=VERSION,plan=plan,results=results)
            envelope=dict(report=report,sha256=hashlib.sha256(canonical(report).encode()).hexdigest())
            if events is not None: events.computed(run,sum(r['status']!='ok' for r in results))
            return envelope
    except (OSError,RuntimeError,ImportError) as exc:
        raise ValueError('parallel execution unavailable or worker failed') from exc

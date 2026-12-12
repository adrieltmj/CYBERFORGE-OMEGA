"""Reproducible fixed matrix workloads with integer references and measured timings."""
import math
import platform
import statistics
import time
from omega_genesis import _hash
from omega_cpu_policy import AdmissionPaused,check_admission,HOST_RESERVE
from omega_titan_parallel import preview as parallel_preview,run as parallel_run
from omega_matrix import matrix_product
from omega_titan import capabilities

POLICY='titan_matrix_validation_v1'
CASES=(('small',8,8,8),('rectangular',16,32,16),('wide',8,64,32),('square',32,32,32))

def _normalize(spec):
    if not isinstance(spec,dict) or set(spec)!={'repeats','workers','include_rust'}:
        raise ValueError('invalid benchmark settings')
    if type(spec['repeats']) is not int or not 1<=spec['repeats']<=3 or type(spec['workers']) is not int or not 1<=spec['workers']<=4 or type(spec['include_rust']) is not bool:
        raise ValueError('invalid benchmark budget')
    return dict(spec)

def _inputs(case):
    _,r,k,c=case
    a=[[(i*17+j*7)%31-15 for j in range(k)] for i in range(r)]
    b=[[(i*11+j*13)%29-14 for j in range(c)] for i in range(k)]
    return a,b

def _guard(state):
    check_admission(state)
    free=state.get('hardware',{}).get('available_bytes')
    if type(free) is int and free<HOST_RESERVE:raise AdmissionPaused('memory reserve')

def preview(spec,state):
    q=_normalize(spec);available=capabilities();cases=[]
    for case in CASES:
        name,r,k,c=case;a,b=_inputs(case);routes=[]
        for w in dict.fromkeys((1,q['workers'])):
            s=dict(left=a,right=b,workers=w,block_rows=max(1,min(8,r//w)),repeats=1,compare=False)
            p=parallel_preview(s,state)
            routes.append(dict(route='serial' if w==1 else 'parallel',workers=w,
                               admitted=p['admissible'],execution_sha256=p['execution_sha256']))
        if q['include_rust'] and name=='small':
            routes.append(dict(route='rust',workers=1,admitted=available['rust_executable_present'],execution_sha256=None))
        cases.append(dict(name=name,shape=[r,k,c],scalar_products=r*k*c,input_sha256=_hash([a,b]),routes=routes))
    h=state.get('hardware',{})
    context=dict(system=platform.system(),machine=platform.machine(),processor=platform.processor(),
                 python=platform.python_version(),effective_cpus=h.get('effective_cpus'),
                 total_bytes=h.get('total_bytes'),profile=state.get('profile'),
                 energy_mode=state.get('energy',{}).get('mode'))
    admitted=True
    try:_guard(state)
    except AdmissionPaused:admitted=False
    body=dict(policy=POLICY,spec=q,context=context,cases=cases,admissible=admitted and all(c['routes'][0]['admitted'] for c in cases))
    return dict(**body,approval_sha256=_hash(body),executed=False)

def _error(values,expected):
    if not isinstance(values,list) or len(values)!=len(expected):raise ValueError('matrix row mismatch')
    errors=[]
    for row,ref in zip(values,expected):
        if not isinstance(row,list) or len(row)!=len(ref):raise ValueError('matrix column mismatch')
        for x,y in zip(row,ref):
            if type(x) not in (int,float) or not math.isfinite(x):raise ValueError('nonfinite matrix result')
            errors.append(abs(x-y))
    return max(errors)

def run(tuner,spec,approval_sha256,confirm,*,parallel=parallel_run,native=matrix_product,clock=time.perf_counter):
    if confirm is not True:raise ValueError('explicit benchmark authorization required')
    p=preview(spec,tuner.snapshot())
    if p['approval_sha256']!=approval_sha256 or not p['admissible']:raise ValueError('changed or inadmissible benchmark')
    rows=[]
    for case,plan in zip(CASES,p['cases']):
        a,b=_inputs(case);_,r,k,c=case
        # Python integer arithmetic is an independent exact oracle for these inputs.
        expected=[[sum(a[i][t]*b[t][j] for t in range(k)) for j in range(c)] for i in range(r)]
        trials=[[] for _ in plan['routes']];errors=[[] for _ in plan['routes']]
        for repeat in range(spec['repeats']):
            order=range(len(plan['routes'])) if repeat%2==0 else reversed(range(len(plan['routes'])))
            for j in order:
                route=plan['routes'][j]
                if not route['admitted']:continue
                fresh=preview(spec,tuner.snapshot())
                if fresh['approval_sha256']!=approval_sha256:raise AdmissionPaused('benchmark context changed')
                w=route['workers']
                started=clock()
                if route['route']=='rust':
                    out=native(a,b,backend='rust')
                    if out.get('backend')!='rust':raise ValueError('native backend mismatch')
                else:
                    s=dict(left=a,right=b,workers=w,block_rows=max(1,min(8,r//w)),repeats=1,compare=False)
                    out=parallel(tuner,s,route['execution_sha256'],True)
                    if out.get('full_reference_match') is not True:raise ValueError('missing internal verification')
                err=_error(out['values'],expected)
                elapsed=clock()-started
                if not math.isfinite(elapsed) or elapsed<=0:raise ValueError('invalid benchmark clock')
                _guard(tuner.snapshot())
                trials[j].append(elapsed);errors[j].append(err)
        baseline=statistics.median(trials[0])
        for j,route in enumerate(plan['routes']):
            row=dict(case=plan['name'],shape=plan['shape'],route=route['route'],workers=route['workers'])
            if not route['admitted']:
                rows.append(dict(**row,status='unavailable_or_not_admitted'));continue
            med=statistics.median(trials[j]);passed=max(errors[j])==0
            rows.append(dict(**row,status='verified' if passed else 'failed',seconds=trials[j],
                             median_seconds=med,min_seconds=min(trials[j]),max_seconds=max(trials[j]),
                             max_absolute_error=max(errors[j]),exact_reference_match=passed,
                             scalar_products_per_second=plan['scalar_products']/med if passed else None,
                             observed_speedup=baseline/med if passed and max(errors[0])==0 else None))
    if preview(spec,tuner.snapshot())['approval_sha256']!=approval_sha256:raise AdmissionPaused('benchmark context changed')
    executed=[r for r in rows if r['status']!='unavailable_or_not_admitted']
    result=dict(policy=POLICY,approval_sha256=approval_sha256,context=p['context'],spec=p['spec'],
                results=rows,all_executed_verified=all(r['status']=='verified' for r in executed),
                all_requested_executed=len(executed)==len(rows),executed_cases=len(executed),
                timing_scope='executor_wall_time_including_reference_and_exact_output_check',
                reference='exact_integer_matrix_multiplication',peak_memory_measured=False,
                energy_measured=False,gpu_tested=False,automatic_retry=False)
    result['sha256']=_hash(result)
    return result

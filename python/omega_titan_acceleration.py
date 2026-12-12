"""TITAN increment 33: guarded CPU/GPU matrix execution."""
import math
import statistics
import time
from omega_cpu_policy import check_admission, AdmissionPaused, HOST_RESERVE
from omega_genesis import _hash
from omega_high_compute import _matrix
from omega_workbench import canonical
from omega_gpu import gpu_capabilities, gpu_matmul
from omega_gpu_policy import settings, matmul_estimate, memory_admission, choose_device

POLICY = 'titan_acceleration_v1'

def _normalize(spec):
    if not isinstance(spec, dict) or set(spec) != {'left','right','backend','device','memory_mib','repeats','compare'}:
        raise ValueError('invalid acceleration specification')
    if len(canonical(spec).encode()) > 44000:
        raise ValueError('input byte budget')
    a,b = _matrix(spec['left'],128,128),_matrix(spec['right'],128,128)
    if len(a[0]) != len(b):
        raise ValueError('incompatible matrices')
    matmul_estimate(len(a),len(b),len(b[0]))
    backend,device,budget,repeats,compare = (spec[k] for k in ('backend','device','memory_mib','repeats','compare'))
    if backend not in ('cpu','gpu') or (backend == 'cpu' and device is not None):
        raise ValueError('explicit CPU or GPU route required')
    settings(0 if device is None else device,budget)
    if type(repeats) is not int or not 1 <= repeats <= 3 or type(compare) is not bool:
        raise ValueError('invalid comparison settings')
    if (not compare and repeats != 1) or (compare and backend != 'gpu'):
        raise ValueError('comparison requires explicit GPU route')
    q=dict(left=a,right=b,backend=backend,device=device,memory_mib=budget,repeats=repeats,compare=compare)
    if len(canonical(q).encode()) > 44000:
        raise ValueError('normalized input byte budget')
    return q

def _guard(state):
    check_admission(state)
    free=state.get('hardware',{}).get('available_bytes')
    if type(free) is int and free < HOST_RESERVE:
        raise AdmissionPaused('insufficient host memory')

def preview(spec,state):
    q=_normalize(spec)
    r,k,c=len(q['left']),len(q['right']),len(q['right'][0])
    required=matmul_estimate(r,k,c)
    reasons=[]; devices=[]; selected=None; identity=None
    try:
        _guard(state)
    except AdmissionPaused:
        reasons.append('host_resource_pressure')
    if q['backend']=='gpu' and not reasons:
        caps=gpu_capabilities()
        devices=caps.get('devices',[])
        choice=choose_device(devices,required,q['memory_mib'])
        selected=q['device'] if q['device'] is not None else choice['recommended_device']
        observed=next((d for d in devices if d['index']==selected),None)
        if not caps['available'] or observed is None:
            reasons.append('gpu_unavailable_or_no_admitted_device')
        else:
            admission=memory_admission(required,observed['free_bytes'],q['memory_mib'])
            if not admission['admissible']:
                reasons.append(admission['reason'])
            identity=dict(index=selected,name=observed['name'],total_bytes=observed['total_bytes'],
                          compute_capability=observed['compute_capability'],runtime=caps.get('runtime'),
                          runtime_version=caps.get('torch_version'))
    body=dict(schema=1,policy=POLICY,input_sha256=_hash(q),backend=q['backend'],
              device=selected,device_identity=identity,shape=[r,k,c],precision='float64',
              tensor_estimate_bytes=required,repeats=q['repeats'],compare=q['compare'])
    return dict(**body,execution_sha256=_hash(body),admissible=not reasons,reasons=reasons,
                devices=devices,executed=False,reservation=False,automatic_fallback=False,
                peak_memory_measured=False,temperature_scope='host_policy_not_gpu_sensor')

def run(tuner,spec,execution_sha256,confirm):
    if confirm is not True:
        raise ValueError('explicit acceleration authorization required')
    q=_normalize(spec); p=preview(q,tuner.snapshot())
    if not p['admissible']:
        raise AdmissionPaused('acceleration no longer admitted')
    if p['execution_sha256']!=execution_sha256:
        raise ValueError('acceleration specification or device changed; preview again')
    samples=[]; baseline=[]; values=None
    def one(backend):
        _guard(tuner.snapshot())
        start=time.perf_counter_ns()
        result=gpu_matmul(q['left'],q['right'],backend=backend,
                          device=p['device'] if backend=='gpu' else 0,memory_mib=q['memory_mib'])
        elapsed=(time.perf_counter_ns()-start)/1e9
        _guard(tuner.snapshot())
        expected='torch_gpu' if backend=='gpu' else 'python_cpu'
        if result.get('backend')!=expected or 'fallback' in result:
            raise ValueError('unapproved backend')
        matrix=result['values']
        if len(matrix)!=p['shape'][0] or any(len(row)!=p['shape'][2] or any(not math.isfinite(v) for v in row) for row in matrix):
            raise ValueError('invalid matrix output')
        if backend=='gpu' and result.get('verification')!='full_python_crosscheck':
            raise ValueError('missing GPU verification')
        return matrix,elapsed
    for i in range(q['repeats']):
        if q['compare'] and i%2==0:
            _,sec=one('cpu');baseline.append(sec)
        result,sec=one(q['backend']);samples.append(sec)
        if values is not None and result!=values:
            raise ValueError('nonreproducible matrix output')
        values=result
        if q['compare'] and i%2==1:
            _,sec=one('cpu');baseline.append(sec)
    median=statistics.median(samples)
    base=statistics.median(baseline) if baseline else None
    report=dict(schema=1,policy=POLICY,execution_sha256=execution_sha256,
                backend='torch_gpu' if q['backend']=='gpu' else 'python_cpu',
                device=p['device'],device_identity=p['device_identity'],shape=p['shape'],
                precision='float64',values=values,result_sha256=_hash(values),
                verification='full_python_crosscheck' if q['backend']=='gpu' else 'compensated_sum',
                elapsed_seconds=samples,cpu_seconds=baseline,median_seconds=median,
                cpu_median_seconds=base,observed_speedup=base/median if base is not None and median>0 else None,
                timing_scope='wall_time_including_allocation_transfer_and_verification',
                automatic_fallback=False,peak_memory_measured=False,remote_called=False,
                persisted=False,temperature_scope='host_policy_not_gpu_sensor')
    return dict(**report,sha256=_hash(report))

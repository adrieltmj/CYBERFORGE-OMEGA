"""Explicit FP64 GPU qualification; no implicit runtime installation or fallback."""
import math
import time
from omega_gpu import gpu_capabilities,gpu_matmul
from omega_gpu_policy import settings,matmul_estimate,memory_admission
from omega_cpu_policy import check_admission,AdmissionPaused
from omega_genesis import _hash

POLICY='hypercore_gpu_v1'
LEFT=[[2.,-3.,4.],[.5,2.,-1.]]
RIGHT=[[1.,2.],[3.,-1.],[2.,.5]]
EXPECTED=[[1.,9.],[4.5,-1.5]]

def _guard(state):
    check_admission(state)
    if state.get('mobile_runtime') is not None:
        raise AdmissionPaused('Android GPU backend not qualified')
    available=state.get('hardware',{}).get('available_bytes')
    if type(available) is not int or available<512*1024**2:
        raise AdmissionPaused('host memory unavailable or insufficient')

def inspect(state,device=0,memory_mib=64,*,probe=gpu_capabilities):
    settings(device,memory_mib)
    body=dict(schema=1,policy=POLICY,device=device,memory_mib=memory_mib,
              precision='float64',identity=None,probe_shape=[2,3,2])
    reasons=[]
    try:_guard(state)
    except AdmissionPaused as exc:reasons.append(str(exc))
    if not reasons:
        caps=probe()
        observed=next((d for d in caps.get('devices',[]) if d.get('index')==device),None)
        if not caps.get('available') or caps.get('runtime') not in ('cuda','rocm') or observed is None:
            reasons.append('compatible_cuda_or_rocm_device_unavailable')
        else:
            total=observed.get('total_bytes');free=observed.get('free_bytes')
            if type(total) is not int or type(free) is not int or not 0<=free<=total:
                reasons.append('invalid_device_memory')
            else:
                admitted=memory_admission(matmul_estimate(2,3,2),free,memory_mib)
                if not admitted['admissible']:reasons.append(admitted['reason'])
                body['identity']=dict(name=observed['name'],total_bytes=total,
                    runtime=caps['runtime'],runtime_version=caps.get('torch_version'),
                    compute_capability=observed.get('compute_capability'))
    return dict(**body,qualification_sha256=_hash(body),admissible=not reasons,
                reasons=reasons,executed=False,fp64_verified=False,
                memory_peak_measured=False,automatic_fallback=False)

def qualify(tuner,device,memory_mib,qualification_sha256,confirm,*,probe=gpu_capabilities,
            compute=gpu_matmul,clock=time.perf_counter):
    if confirm is not True:raise ValueError('explicit GPU qualification consent required')
    p=inspect(tuner.snapshot(),device,memory_mib,probe=probe)
    if not p['admissible']:raise AdmissionPaused('GPU qualification not admitted')
    if p['qualification_sha256']!=qualification_sha256:raise ValueError('GPU identity changed; inspect again')
    _guard(tuner.snapshot())
    start=clock()
    r=compute(LEFT,RIGHT,backend='gpu',device=device,memory_mib=memory_mib)
    elapsed=clock()-start
    _guard(tuner.snapshot())
    if not math.isfinite(elapsed) or elapsed<0:raise ValueError('invalid timer')
    if (r.get('backend')!='torch_gpu' or r.get('device')!=device or
        r.get('precision')!='float64' or r.get('verification')!='full_python_crosscheck'
        or 'fallback' in r):raise ValueError('unqualified execution route')
    values=r.get('values')
    if (not isinstance(values,list) or len(values)!=2 or
        any(not isinstance(row,list) or len(row)!=2 for row in values)):
        raise ValueError('invalid qualification shape')
    for row,expected in zip(values,EXPECTED):
        for v,w in zip(row,expected):
            if type(v) not in (int,float) or not math.isfinite(v) or abs(v-w)>1e-12:
                raise ValueError('FP64 qualification mismatch')
    return dict(schema=1,policy=POLICY,qualification_sha256=qualification_sha256,
                identity=p['identity'],device=device,backend='torch_gpu',precision='float64',
                fp64_verified=True,values=values,elapsed_seconds=elapsed,
                timing_scope='end_to_end_probe_not_throughput',automatic_fallback=False,
                certification=False,memory_peak_measured=False)

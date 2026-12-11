"""Declarative heterogeneous scientific resource admission; no device control."""
import hashlib
from omega_atlas_contract import atlas_job_manifest, _integer

CPU_OPERATIONS = frozenset({'dot','describe','polynomial','heat_grid'})
EXPLICIT_BACKENDS = frozenset({'dense_train_backend','dense_inference','heat_batch_backend'})
BACKENDS = ('python_cpu','torch-cpu','cuda')
MAX_MEMORY = 2**50
MAX_GPU = 8


def _resources(value):
    fields = {'id','free_cpu_threads','free_host_bytes','backends','gpus'}
    if not isinstance(value,dict) or set(value)!=fields:
        raise ValueError('invalid hardware declaration')
    threads = _integer(value['free_cpu_threads'],0,1024)
    host = _integer(value['free_host_bytes'],0,MAX_MEMORY)
    backends = value['backends']
    if (not isinstance(backends,list) or not 1<=len(backends)<=len(BACKENDS)
            or any(not isinstance(x,str) or x not in BACKENDS for x in backends)
            or len(set(backends))!=len(backends)):
        raise ValueError('invalid backend declaration')
    if not isinstance(value['gpus'],list) or len(value['gpus'])>MAX_GPU:
        raise ValueError('invalid GPU declaration count')
    devices = {}
    for gpu in value['gpus']:
        if not isinstance(gpu,dict) or set(gpu)!={'index','free_bytes','float64'}:
            raise ValueError('invalid GPU declaration')
        idx = _integer(gpu['index'],0,63)
        if idx in devices or type(gpu['float64']) is not bool:
            raise ValueError('invalid GPU identity or precision')
        devices[idx] = {'index':idx,'free_bytes':_integer(gpu['free_bytes'],0,MAX_MEMORY),
                        'float64':gpu['float64']}
    return {'id':value['id'],'free_cpu_threads':threads,'free_host_bytes':host,
            'backends':sorted(backends),'gpus':[devices[k] for k in sorted(devices)]}


def atlas_resource_plan(plan,workers,resources,requirements):
    """Preview whole-plan placement on one declared worker and one GPU.

    Explicit stage budgets are operator requests, not peak-memory estimates.
    Reviewed operations only; CPU references are supported by the existing
    workbench. Sequential stages reuse resource budgets, so maxima apply.
    CUDA stages require one common FP64-capable device; no fallback,
    discovery, reservation, driver configuration, or execution.
    """
    from omega_workbench import canonical
    from omega_operations import bind_parameters

    admission = atlas_job_manifest(plan,workers)
    manifest = admission['manifest']
    ids = {w['id'] for w in workers}
    if not isinstance(resources,list) or len(resources)!=len(ids):
        raise ValueError('one hardware declaration per worker required')
    hardware = {}
    for value in resources:
        r = _resources(value)
        key = r['id']
        if not isinstance(key,str) or key not in ids or key in hardware:
            raise ValueError('invalid hardware worker identity')
        hardware[key] = r
    if not isinstance(requirements,dict) or set(requirements)!={p['id'] for p in plan}:
        raise ValueError('explicit requirements required per stage')
    stages = []
    for step in plan:
        name = step['operation']
        bound = bind_parameters(name,step['parameters'])
        bound.apply_defaults()
        if name in CPU_OPERATIONS:
            backend = 'python_cpu'
        elif name in EXPLICIT_BACKENDS:
            backend = bound.arguments['backend']
            if not isinstance(backend,str) or backend not in BACKENDS:
                raise ValueError('backend must be an explicit supported literal')
        else:
            raise ValueError('operation has no reviewed hardware planning contract')
        req = requirements[step['id']]
        if not isinstance(req,dict) or set(req)!={'cpu_threads','host_bytes','device_bytes'}:
            raise ValueError('invalid stage resource requirements')
        threads = _integer(req['cpu_threads'],1,1024)
        host = _integer(req['host_bytes'],1,MAX_MEMORY)
        device = _integer(req['device_bytes'],0,MAX_MEMORY)
        if backend=='cuda':
            # Require the declared GPU budget to cover the solver payload cap,
            # not merely a caller-supplied smaller number. This is no peak bound.
            cap = _integer(bound.arguments['payload_limit'],1,MAX_MEMORY)
            if device<cap:
                raise ValueError('device requirement below solver payload cap')
        elif device:
            raise ValueError('CPU stage cannot request device memory')
        stages.append({'id':step['id'],'operation':name,'backend':backend,
                       'cpu_threads':threads,'host_bytes':host,'device_bytes':device})
    threads = max(r['cpu_threads'] for r in stages)
    host = max(r['host_bytes'] for r in stages)
    device = max(r['device_bytes'] for r in stages)
    required = sorted({r['backend'] for r in stages})
    candidates = []
    for worker in sorted(admission['workers'],key=lambda w:w['id']):
        r = hardware[worker['id']]
        reasons = worker['reasons'][:]
        missing = sorted(set(required)-set(r['backends']))
        if missing:
            reasons.append('backend_unavailable')
        if r['free_cpu_threads']<threads:
            reasons.append('insufficient_cpu_threads')
        if r['free_host_bytes']<host:
            reasons.append('insufficient_host_memory')
        compatible = [g for g in r['gpus'] if g['float64'] and g['free_bytes']>=device] if device else []
        if device and not compatible:
            reasons.append('no_compatible_fp64_gpu')
        selected = min(compatible,key=lambda g:(g['free_bytes'],g['index']))['index'] if compatible and not reasons else None
        candidates.append({'id':r['id'],'eligible':not reasons,'reasons':reasons,
                           'missing_backends':missing,'compatible_gpu_indices':[g['index'] for g in compatible],
                           'recommended_gpu_index':selected})
    body = {'schema':1,'policy':'whole_plan_sequential_resource_admission_v1',
            'manifest_sha256':manifest['sha256'],'stages':stages,
            'required_backends':required,'minimum_cpu_threads':threads,
            'minimum_host_bytes':host,'minimum_device_bytes':device,
            'hardware_declarations':[hardware[k] for k in sorted(hardware)],
            'workers':candidates,'eligible_worker_ids':[w['id'] for w in candidates if w['eligible']]}
    return dict(body,resource_plan_sha256=hashlib.sha256(canonical(body).encode()).hexdigest(),
                hardware_verified=False,peak_memory_certified=False,
                device_selection_applied=False,reservations_performed=False,
                execution_performed=False,persisted=False)

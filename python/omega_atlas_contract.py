"""Pure admission contract for future authorized scientific compute workers."""
import hashlib
import re

PROTOCOL_VERSION = 1
MAX_WORKERS = 8
MAX_PLAN_BYTES = 16384
SCIENTIFIC_MODULES = frozenset({'CORE','TITAN','NEWTON','PROMETHEUS','COSMOS','ATHENA','ORACLE'})


def _integer(value,low,high):
    if type(value) is not int or not low<=value<=high:
        raise ValueError('invalid ATLAS integer')
    return value


def _worker(value,allowed,max_credits):
    fields = {'id','protocol_version','operations','credit_limit','plan_bytes_limit'}
    if not isinstance(value,dict) or set(value)!=fields:
        raise ValueError('invalid worker declaration')
    name = value['id']
    if not isinstance(name,str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}',name):
        raise ValueError('invalid worker ID')
    operations = value['operations']
    if (not isinstance(operations,list) or not 1<=len(operations)<=len(allowed)
            or any(not isinstance(x,str) or x not in allowed for x in operations)
            or len(set(operations))!=len(operations)):
        raise ValueError('invalid declared scientific operation set')
    return {'id':name,'protocol_version':_integer(value['protocol_version'],1,65535),
            'operations':set(operations),
            'credit_limit':_integer(value['credit_limit'],1,max_credits),
            'plan_bytes_limit':_integer(value['plan_bytes_limit'],1,MAX_PLAN_BYTES)}


def atlas_job_manifest(plan, workers):
    """Validate a whole scientific plan and assess declared worker eligibility.

    A worker must support every operation; references stay inside the job.
    Credits are admission units, not measured hardware resources. Worker
    declarations are unverified inputs, not discovery or authentication.
    No execution, network I/O, assignment, submission or persistent writes.
    """
    # Deferred imports avoid a cycle with the fixed operation registry.
    from omega_operations import OPERATIONS, CREDITS, MAX_CREDITS, bind_parameters
    from omega_workbench import validate_plan, canonical, enforce_report_capacity
    from omega_resources import enforce_budget

    allowed = {name for name,(module,_) in OPERATIONS.items() if module in SCIENTIFIC_MODULES}
    plan = validate_plan(plan)
    enforce_budget(plan,MAX_CREDITS)
    enforce_report_capacity(plan)
    raw = canonical(plan).encode('utf-8')
    if len(raw)>MAX_PLAN_BYTES:
        raise ValueError('ATLAS plan byte budget exceeded')
    if not isinstance(workers,list) or len(workers)>MAX_WORKERS:
        raise ValueError('invalid worker declaration count')
    stages = []
    required = set()
    for item in plan:
        name = item['operation']
        if name not in allowed:
            raise ValueError('operation outside scientific dispatch scope')
        bind_parameters(name,item['parameters'])
        dependencies = sorted({v['$ref'] for v in item['parameters'].values()
                               if isinstance(v,dict) and '$ref' in v})
        required.add(name)
        stages.append({'id':item['id'],'operation':name,'module':OPERATIONS[name][0],
                       'credits':CREDITS[name],'dependencies':dependencies})
    credits = sum(s['credits'] for s in stages)
    seen = set()
    candidates = []
    for value in workers:
        worker = _worker(value,allowed,MAX_CREDITS)
        name = worker['id']
        if name in seen:
            raise ValueError('duplicate worker ID')
        seen.add(name)
        missing = sorted(required-worker['operations'])
        reasons = []
        if worker['protocol_version']!=PROTOCOL_VERSION:
            reasons.append('protocol_mismatch')
        if missing:
            reasons.append('unsupported_operations')
        if worker['credit_limit']<credits:
            reasons.append('credit_limit')
        if worker['plan_bytes_limit']<len(raw):
            reasons.append('plan_byte_limit')
        candidates.append({'id':name,'eligible':not reasons,'reasons':reasons,
                           'missing_operations':missing})
    body = {'schema':1,'protocol_version':PROTOCOL_VERSION,
            'plan_sha256':hashlib.sha256(raw).hexdigest(),
            'plan_bytes':len(raw),'credits':credits,
            'required_operations':sorted(required),'stages':stages}
    manifest_sha = hashlib.sha256(canonical(body).encode('utf-8')).hexdigest()
    return {'method':'scientific_worker_admission','manifest':dict(body,sha256=manifest_sha),
            'workers':candidates,'eligible_worker_ids':[w['id'] for w in candidates if w['eligible']],
            'worker_declarations_verified':False,'hardware_verified':False,
            'parameters_numerically_validated':False,'assignment_performed':False,
            'network_discovery_performed':False,'execution_performed':False,'persisted':False}

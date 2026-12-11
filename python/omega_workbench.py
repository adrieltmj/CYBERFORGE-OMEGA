"""Bounded local scientific workbench: typed operations and reproducible reports."""
import hashlib
import json
from omega_primitives import number, vector, describe, dot, polynomial, oscillator, metrics
from omega_operations import OPERATIONS, bind_parameters
from omega_resources import MAX_CREDITS, enforce_budget
from omega_exchange import validate_reference, resolve_reference
from omega_deep_eval import _dense_evaluate
from omega_cosmos import _heat_grid, _wave_line
from omega_science_plus import _heat_diffusion
from omega_numerics import _damped_oscillator
from omega_primitives import _oscillator

_PHYSICS_OBSERVERS = {'heat_grid':_heat_grid,'wave_line':_wave_line,
    'heat_diffusion':_heat_diffusion,'oscillator':_oscillator,'damped_oscillator':_damped_oscillator}

from omega_version import REPORT_FORMAT_VERSION
# Stable report/protocol identity; do not rewrite old report hashes.
VERSION = REPORT_FORMAT_VERSION


def canonical(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    if len(raw.encode()) > 65536:
        raise ValueError('report budget exceeded')
    return raw


def validate_plan(plan):
    """Validate and snapshot a bounded plan without running any operations."""
    if not isinstance(plan,list) or not 1 <= len(plan) <= 16:
        raise ValueError('invalid plan size')
    plan = json.loads(canonical(plan))
    seen=set()
    for item in plan:
        if not isinstance(item,dict) or set(item)!={'id','operation','parameters'}:
            raise ValueError('invalid plan item')
        key, op, params = item['id'],item['operation'],item['parameters']
        if not isinstance(key,str) or not 1<=len(key)<=64 or key in seen or not isinstance(op,str) or op not in OPERATIONS or not isinstance(params,dict):
            raise ValueError('invalid ID, operation or parameters')
        for v in params.values():
            if isinstance(v,dict) and '$ref' in v:
                validate_reference(v, seen)
        seen.add(key)
    return plan


def run_plan(plan, *, events=None, source="direct", budget=MAX_CREDITS, admission_guard=None):
    """Run only listed operations; return ordered results and content fingerprint."""
    plan = validate_plan(plan)
    enforce_budget(plan, budget)
    if events is None:
        return _run_validated_plan(plan, admission_guard=admission_guard)
    with events.plan(source, len(plan)) as run:
        return _run_validated_plan(plan, events, run, admission_guard=admission_guard)


def _run_validated_plan(plan, events=None, run=None, admission_guard=None):
    results=[]; prior={}
    origins={item['id']:(i,OPERATIONS[item['operation']][0]) for i,item in enumerate(plan,1)}
    for index, item in enumerate(plan, 1):
        if admission_guard is not None: admission_guard(1)
        module,func=OPERATIONS[item['operation']]
        if events is not None:
            events.operation(run, index, module, item['operation'])
        try:
            params={}
            for k,v in item['parameters'].items():
                if isinstance(v,dict) and '$ref' in v:
                    reference=v
                    shape=reference.get('kind','scalar')
                    source_index,source_module=origins[reference['$ref']]
                    try:
                        v=resolve_reference(reference, prior)
                    except (ValueError,TypeError,ArithmeticError):
                        if events is not None:
                            events.transfer(run,source_index,source_module,index,module,shape,'error',0)
                        raise
                    if events is not None:
                        elements=1 if shape=='scalar' else len(v) if shape=='vector' else sum(map(len,v))
                        events.transfer(run,source_index,source_module,index,module,shape,'ok',elements)
                params[k]=v
            bind_parameters(item['operation'], params)
            if events is not None and item['operation']=='dense_evaluate':
                result=_dense_evaluate(**params,progress=lambda epoch,total,loss:
                    events.training_epoch(run,index,epoch,total,loss))
            elif events is not None and item['operation'] in _PHYSICS_OBSERVERS:
                operation=item['operation']
                result=_PHYSICS_OBSERVERS[operation](**params,progress=lambda step,total,values:
                    events.physics_frame(run,index,operation,step,total,values))
            else:
                result=func(**params)
            canonical(result)
            prior[item['id']]=result
            record={'status':'ok','result':result}
        except (ValueError,TypeError,ArithmeticError):
            record={'status':'error','error':'invalid parameters or numeric budget'}
        results.append({'id':item['id'],'module':module,**record})
        if events is not None:
            events.operation(run, index, module, item['operation'], record['status'])
    report={'version':VERSION,'plan':plan,'results':results}
    envelope = {'report':report,'sha256':hashlib.sha256(canonical(report).encode()).hexdigest()}
    if events is not None:
        events.computed(run, sum(r['status'] != 'ok' for r in results))
    return envelope


def verify_report(envelope):
    if not isinstance(envelope,dict) or set(envelope)!={'report','sha256'}:
        return False
    try:
        return hashlib.sha256(canonical(envelope['report']).encode()).hexdigest()==envelope['sha256']
    except (ValueError,TypeError,ArithmeticError):
        return False

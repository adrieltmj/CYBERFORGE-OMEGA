"""Bounded local scientific workbench: typed operations and reproducible reports."""
import hashlib
import json
import math
from omega_primitives import number, vector, describe, dot, polynomial, oscillator, metrics
from omega_operations import OPERATIONS, bind_parameters
from omega_resources import MAX_CREDITS, enforce_budget

VERSION = '0.47.0'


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
                if set(v)!={'$ref','field'} or not isinstance(v['$ref'],str) or v['$ref'] not in seen or not isinstance(v['field'],str) or not 1<=len(v['field'])<=64:
                    raise ValueError('invalid earlier result reference')
        seen.add(key)
    return plan


def run_plan(plan, *, events=None, source="direct", budget=MAX_CREDITS):
    """Run only listed operations; return ordered results and content fingerprint."""
    plan = validate_plan(plan)
    enforce_budget(plan, budget)
    if events is None:
        return _run_validated_plan(plan)
    with events.plan(source, len(plan)) as run:
        return _run_validated_plan(plan, events, run)


def _run_validated_plan(plan, events=None, run=None):
    results=[]; prior={}
    for index, item in enumerate(plan, 1):
        module,func=OPERATIONS[item['operation']]
        if events is not None:
            events.operation(run, index, module, item['operation'])
        try:
            params={}
            for k,v in item['parameters'].items():
                if isinstance(v,dict) and '$ref' in v:
                    source=prior.get(v['$ref'],{}).get(v['field'])
                    if type(source) not in (int,float) or not math.isfinite(source):
                        raise ValueError('unavailable numeric scalar reference')
                    v=source
                params[k]=v
            bind_parameters(item['operation'], params)
            result=func(**params); canonical(result)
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

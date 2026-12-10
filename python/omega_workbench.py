"""Bounded local scientific workbench: typed operations and reproducible reports."""
import hashlib
import json
from omega_primitives import number, vector, describe, dot, polynomial, oscillator, metrics
from omega_operations import OPERATIONS, bind_parameters
from omega_resources import MAX_CREDITS, enforce_budget
from omega_exchange import validate_reference, resolve_reference
from omega_report_check import valid_report_structure
from omega_contract import snapshot_parameters, snapshot_result
from omega_errors import RECOVERABLE_STEP_ERRORS, LEGACY_STEP_MESSAGE, classify_step_error

VERSION = '0.47.0'
REPORT_LIMIT = 65536


def _canonical_text(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def canonical(value):
    raw = _canonical_text(value)
    if len(raw.encode()) > REPORT_LIMIT:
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


def _reserved_report(plan):
    return {'version': VERSION, 'plan': plan,
            'results': [{'id': item['id'], 'module': OPERATIONS[item['operation']][0],
                         'status': 'error', 'error': LEGACY_STEP_MESSAGE}
                        for item in plan]}


def _sized_envelope(report):
    # The real digest has exactly the same encoded length.
    return {'report': report, 'sha256': '0' * 64}


def report_capacity(plan):
    """Report reservation for an already validated plan; no solver is called."""
    reserved = len(_canonical_text(_sized_envelope(_reserved_report(plan))).encode())
    return {'report_limit_bytes': REPORT_LIMIT, 'report_reserved_bytes': reserved,
            'report_available_bytes': max(0, REPORT_LIMIT - reserved),
            'report_admissible': reserved <= REPORT_LIMIT}


def enforce_report_capacity(plan):
    if not report_capacity(plan)['report_admissible']:
        raise ValueError('plan cannot fit in bounded report')


def run_plan(plan, *, events=None, source="direct", budget=MAX_CREDITS):
    """Run only listed operations; return ordered results and content fingerprint."""
    plan = validate_plan(plan)
    enforce_budget(plan, budget)
    enforce_report_capacity(plan)
    if events is None:
        return _run_validated_plan(plan)
    with events.plan(source, len(plan)) as run:
        return _run_validated_plan(plan, events, run)


def _run_validated_plan(plan, events=None, run=None):
    report = _reserved_report(plan)
    results = report['results']
    prior = {}
    for index, item in enumerate(plan, 1):
        module,func=OPERATIONS[item['operation']]
        if events is not None:
            events.operation(run, index, module, item['operation'])
        error_code = None
        stage = 'reference'
        try:
            params={}
            for k,v in item['parameters'].items():
                if isinstance(v,dict) and '$ref' in v:
                    v=resolve_reference(v, prior)
                params[k]=v
            stage = 'parameters'
            bind_parameters(item['operation'], params)
            arguments = snapshot_parameters(params)
            stage = 'execution'
            value = func(**arguments)
            stage = 'result'
            result = snapshot_result(value, canonical)
            reserved = results[index-1]
            results[index-1] = {'id': item['id'], 'module': module, 'status': 'ok', 'result': result}
            try:
                canonical(_sized_envelope(report))
            except RECOVERABLE_STEP_ERRORS:
                results[index-1] = reserved
                raise
            prior[item['id']] = result
        except RECOVERABLE_STEP_ERRORS as exc:
            error_code = classify_step_error(stage, exc)
        record = results[index-1]
        if events is not None:
            if error_code is None:
                events.operation(run, index, module, item['operation'], record['status'])
            else:
                events.operation(run, index, module, item['operation'], record['status'], error_code=error_code)
    envelope = {'report':report,'sha256':hashlib.sha256(canonical(report).encode()).hexdigest()}
    canonical(envelope)
    if events is not None:
        events.computed(run, sum(r['status'] != 'ok' for r in results))
    return envelope


def verify_report(envelope):
    if not isinstance(envelope,dict) or set(envelope)!={'report','sha256'}:
        return False
    try:
        return (valid_report_structure(envelope['report'])
                and hashlib.sha256(canonical(envelope['report']).encode()).hexdigest()==envelope['sha256'])
    except (ValueError,TypeError,ArithmeticError):
        return False

"""Evidence-gated local skill selection; no self-modification or inferred general ability."""
from omega_genesis import _hash,_id
from omega_workbench import canonical,validate_plan
from omega_operations import bind_parameters
from omega_athena_acquisition import _guard
from omega_titan_infinity import plan_compute,run as cpu_run
from omega_version import PRODUCT_VERSION
from omega_athena_improvement import active_reference

POLICY='athena_skill_adaptation_v1'
EVALUATED=frozenset({'describe','dot','polynomial','matrix_product','linear_system','rational_definite_integral'})

def _request(spec):
    if not isinstance(spec,dict) or set(spec)!={'plan','evaluation','max_workers','preference'}:
        raise ValueError('invalid skill request')
    if type(spec['max_workers']) is not int or not 1<=spec['max_workers']<=4 or spec['preference'] not in ('conservative','throughput'):
        raise ValueError('invalid skill budget')
    _id(spec['evaluation'])
    plan=validate_plan(spec['plan'])
    if len(canonical(plan).encode())>24000:raise ValueError('skill plan byte budget')
    return dict(plan=plan,evaluation=spec['evaluation'],max_workers=spec['max_workers'],preference=spec['preference'])

def preview(server,spec):
    q=_request(spec);t=server.autotune;_guard(t)
    ev=server.athena_evaluation.read(t,q['evaluation'])['record']
    known=server.athena_errors.preflight(t,q['plan'])
    # Normalize implicit Python routing before checking recurrence too.
    normalized=[]
    for b in q['plan']:
        params=dict(b['parameters'])
        if b['operation']=='matrix_product':params.setdefault('backend','python')
        normalized.append(dict(b,parameters=params))
    known_normalized=server.athena_errors.preflight(t,normalized)
    warnings={}
    for w in known['warnings']+known_normalized['warnings']:
        warnings.setdefault(w['operation_id'],set()).update(w['lesson_ids'])
    profile=t.snapshot().get('profile','unknown')
    skills=[];reasons=[]
    reference=active_reference(server.store)
    if reference and reference['evaluation']!=q['evaluation']:reasons.append('evaluation_not_active_reference')
    if ev['product_version']!=PRODUCT_VERSION:reasons.append('evaluation_product_version_changed')
    for b in normalized:
        op=b['operation'];p=b['parameters'];key=b['id']
        metric=ev['score']['per_skill'].get(op)
        dependent=any(isinstance(v,dict) and '$ref' in v for v in p.values())
        findings=[]
        if op not in EVALUATED or metric is None:findings.append('skill_not_evaluated')
        elif metric['passed']!=metric['total'] or metric['total']<1:findings.append('evaluation_failure')
        if dependent:findings.append('dependent_input_not_prechecked')
        if op=='matrix_product' and p['backend']!='python':findings.append('backend_not_evaluated')
        try:bind_parameters(op,p)
        except (TypeError,ValueError):findings.append('invalid_parameter_signature')
        if key in warnings:findings.append('known_error_match')
        skills.append(dict(id=key,operation=op,metric=metric,findings=findings,
                           lesson_ids=sorted(warnings.get(key,set()))))
        reasons.extend(findings)
    cpu=None;request=None
    if not reasons:
        workers=1 if q['preference']=='conservative' else q['max_workers']
        request=dict(plan=normalized,mode='serial' if workers==1 else 'auto',workers=workers)
        cpu=plan_compute(server,request)
        if not cpu['admissible']:reasons.extend(cpu['reasons'])
    _guard(t)
    body=dict(policy=POLICY,request_sha256=_hash(q),evaluation=q['evaluation'],
              evaluation_suite_sha256=ev['suite_sha256'],evaluation_version=ev['product_version'],
              current_version=PRODUCT_VERSION,profile=profile,skills=skills,active_reference=reference,
              reasons=sorted(set(reasons)),cpu_request_sha256=_hash(request) if request else None,
              cpu_binding=cpu['execution_sha256'] if cpu else None,
              route=cpu['route'] if cpu else None,workers=cpu['workers'] if cpu else None,
              admissible=not reasons and cpu is not None)
    return dict(**body,approval_sha256=_hash(body),cpu_request=request,executed=False,
                input_validity_proven=False,parallel_speedup_measured=False,automatic_repair=False,
                general_intelligence_measured=False)

def run(server,spec,approval_sha256,confirm):
    if confirm is not True:raise ValueError('explicit skill execution required')
    p=preview(server,spec)
    if not p['admissible'] or p['approval_sha256']!=approval_sha256:raise ValueError('changed or inadmissible skill plan')
    child=server.titan_approvals.prepare(server,p['cpu_request'])
    if not child['admissible'] or child['execution_sha256']!=p['cpu_binding']:
        raise ValueError('compute route changed; prepare again')
    result=cpu_run(server,child['ticket'],child['execution_sha256'],True)
    checked=result['audit_status']=='completed' and result['audit']['all_operations_checked_and_pass']
    return dict(policy=POLICY,approval_sha256=approval_sha256,evaluation=p['evaluation'],
                result=result,selected_claims_checked=checked,
                automatic_fallback=False,automatic_retry=False,model_weights_changed=False,
                guaranteed_error_free=False)

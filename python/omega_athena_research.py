"""Controlled research: preregistered hypotheses, contextual bibliography, audited local execution."""
from omega_genesis import _hash,_id
from omega_workbench import canonical
from omega_oracle import audit_report,CHECKED_FIELDS
from omega_athena_acquisition import _guard
from omega_athena_skills import preview as skill_preview,run as skill_run

POLICY='athena_research_workflow_v1'

def preview(server,spec):
    if not isinstance(spec,dict) or set(spec)!={'hypothesis_id','evaluation','source_checks','max_workers','preference'}:
        raise ValueError('invalid research request')
    t=server.autotune;_guard(t)
    key=_id(spec['hypothesis_id'])
    h=server.genesis.get(key)['hypothesis']
    refs=spec['source_checks']
    if not isinstance(refs,list) or len(refs)>3:raise ValueError('source check budget')
    refs=[_id(x) for x in refs]
    if len(set(refs))!=len(refs):raise ValueError('duplicate source check')
    sources=[]
    for k in sorted(refs):
        r=server.athena_sources.get(t,k)['report']
        sources.append(dict(id=k,status=r['status'],refs=r['refs']))
    q=dict(plan=h['plan'],evaluation=spec['evaluation'],max_workers=spec['max_workers'],preference=spec['preference'])
    p=skill_preview(server,q)
    operations={b['id']:b['operation'] for b in h['plan']}
    unsupported=[dict(operation_id=x['operation_id'],field=x['field']) for x in h['predictions']
                 if x['field'] not in CHECKED_FIELDS.get(operations[x['operation_id']],set())]
    reasons=list(p['reasons'])
    if unsupported:reasons.append('prediction_not_independently_checked')
    if any(r['status']!='metadata_corroborated' for r in sources):reasons.append('bibliography_requires_review')
    body=dict(policy=POLICY,hypothesis_id=key,evaluation=q['evaluation'],source_checks=sources,
              prediction_sha256=_hash(h['predictions']),skill_approval=p['approval_sha256'],
              unsupported_predictions=unsupported,reasons=sorted(set(reasons)),
              admissible=p['admissible'] and not reasons,route=p['route'],workers=p['workers'])
    _guard(t)
    return dict(**body,approval_sha256=_hash(body),hypothesis=h,skill_spec=q,
                predictions=h['predictions'],executed=False,bibliography_context_only=True,
                empirical_validation=False,scientific_truth_proven=False)

def assess(h,envelope,expected_plan):
    if canonical(envelope['report']['plan'])!=canonical(expected_plan):
        raise ValueError('research result plan mismatch')
    audit=audit_report(envelope)
    checks={x['id']:x for x in audit['records']}
    results={x['id']:x for x in envelope['report']['results']}
    predictions=[]
    for p in h['predictions']:
        key=p['operation_id'];field=p['field'];a=checks[key];r=results[key]
        v=r.get('result',{}).get(field) if r['status']=='ok' and isinstance(r.get('result'),dict) else None
        # Rational string claims are not silently converted to approximate numbers.
        usable=(a['status']=='pass' and field in CHECKED_FIELDS.get(a['operation'],set()) and
                type(v) in (int,float) and -1e100<=v<=1e100)
        state=('within_interval' if p['lower']<=v<=p['upper'] else 'outside_interval') if usable else 'inconclusive'
        predictions.append(dict(prediction=p,observed=v if usable else None,status=state))
    if not audit['all_operations_checked_and_pass'] or any(x['status']=='inconclusive' for x in predictions):
        conclusion='inconclusive'
    elif any(x['status']=='outside_interval' for x in predictions):conclusion='numerical_prediction_not_met'
    else:conclusion='numerical_predictions_met'
    return dict(predictions=predictions,conclusion=conclusion,oracle_sha256=audit['sha256'],
                empirical_validation=False,scientific_truth_proven=False)

def run(server,spec,approval_sha256,confirm):
    if confirm is not True:raise ValueError('explicit research authorization required')
    p=preview(server,spec)
    if not p['admissible'] or p['approval_sha256']!=approval_sha256:
        raise ValueError('changed or inadmissible research plan')
    t=server.autotune;skill=skill_preview(server,p['skill_spec'])
    if skill['approval_sha256']!=p['skill_approval']:raise ValueError('research skill changed')
    result=skill_run(server,p['skill_spec'],p['skill_approval'],True)
    sha=result['result']['report_sha256']
    # TITAN has saved the original report; an unavailable audit is not a positive conclusion.
    envelope=next((e for e in reversed(server.store.history('plan')) if e['sha256']==sha),None)
    if envelope is None:raise ValueError('research source report not retained')
    if result['selected_claims_checked']:
        _guard(t);assessment=assess(p['hypothesis'],envelope,skill['cpu_request']['plan']);_guard(t)
    else:
        assessment=dict(predictions=[],conclusion='inconclusive',oracle_sha256=None,
                        empirical_validation=False,scientific_truth_proven=False)
    body=dict(policy=POLICY,approval_sha256=approval_sha256,hypothesis_id=p['hypothesis_id'],
              prediction_sha256=p['prediction_sha256'],evaluation=p['evaluation'],
              source_checks=p['source_checks'],report_sha256=sha,assessment=assessment,
              original_report_saved=True,research_envelope_persisted=False,
              bibliography_context_only=True,automatic_retry=False,automatic_hypothesis_change=False,
              network_called=False,model_weights_changed=False,scientific_truth_proven=False)
    return dict(**body,sha256=_hash(body))

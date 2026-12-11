"""Explainable strategy routing. No model calls, training or solver execution."""
import hashlib
from omega_workbench import canonical
from omega_cpu_policy import check_admission,AdmissionPaused
from omega_logos import preview_proposal
from omega_logos_agents import preview_team
from omega_atlas import analyze_plan
from omega_oracle import SUPPORTED

DOMAINS=('general','mathematics','physics','data','engineering')
MODES=('eco','balanced','expert')
COMPLEXITIES=('simple','moderate','complex')
MIB=1024**2

def _text(value,limit,empty=False):
    if not isinstance(value,str) or len(value.encode())>limit or (not empty and not value.strip()):
        raise ValueError('invalid strategy text')
    return value.strip()

def choose_strategy(memory,state,*,objective,domain,complexity,mode,provider,model,
                    allow_model,total_tokens,memory_query='',plan=None,budget=128):
    """Choose a proposed next action using explicit user intent and live policy.
    Complexity/domain are caller classifications, not inferred by a language model.
    """
    objective=_text(objective,2048)
    memory_query=_text(memory_query,256,True)
    if domain not in DOMAINS or complexity not in COMPLEXITIES or mode not in MODES:
        raise ValueError('invalid strategy preference')
    if type(allow_model) is not bool or type(total_tokens) is not int or not 0<=total_tokens<=8192:
        raise ValueError('invalid model allowance')
    if provider not in ('ollama','openai') or not isinstance(model,str) or len(model)>128:
        raise ValueError('invalid model selection')
    try:
        check_admission(state)
        admitted=True
    except AdmissionPaused:
        admitted=False
    free=state['hardware'].get('available_bytes')
    profile=state['profile']
    constrained=(profile=='eco' or type(free) is not int or free<1536*MIB)
    candidates=[];reasons=[]
    # Retrieval is local and lexical. It does not establish relevance or truth.
    if memory_query:
        found=memory.search(memory_query)
        for row in found['records'][:3]:
            candidates.append(dict(id=row['id'],title=row['title'],report_sha256=row['report_sha256'],
                                   evidence_status='requires_current_review'))
    prepared=None
    if plan is not None:
        p=preview_proposal(plan,budget)
        prepared=dict(plan=p['plan'],credits=p['resources']['credits'],
                      analysis=analyze_plan(p['plan']),
                      potential_oracle_operations=sum(b['operation'] in SUPPORTED for b in p['plan']))
    result=dict(schema=1,strategy=None,reasons=reasons,objective=objective,
                domain=domain,complexity=complexity,mode=mode,
                resource_profile=profile,local_admission=admitted,
                memory_candidates=candidates,local_plan=prepared,
                model_preview=None,model_called=False,executed=False,
                trained=False,scientific_validity_proven=False,
                policy='explicit_intent_resource_heuristic_v1')
    if not admitted:
        result['strategy']='defer'
        reasons.append('local_resource_policy_paused')
    elif prepared is not None:
        result['strategy']='local_calculation'
        reasons.append('registered_plan_available')
        reasons.append('approval_and_numeric_validation_required')
    elif candidates:
        result['strategy']='recall_evidence'
        reasons.append('lexical_memory_candidates_available')
        reasons.append('review_relevance_and_current_checks_first')
    elif not allow_model:
        result['strategy']='manual_local_design'
        reasons.append('model_calls_not_allowed')
    elif not model.strip() or total_tokens<128:
        result['strategy']='configure_model'
        reasons.append('model_or_output_budget_missing')
    elif provider=='ollama' and constrained:
        result['strategy']='local_model_check'
        reasons.append('local_model_memory_and_runtime_not_certified')
    else:
        cap=min(total_tokens,{'eco':512,'balanced':2048,'expert':8192}[mode])
        if complexity=='complex' and mode!='eco' and cap>=768 and not (provider=='ollama' and constrained):
            roles=['reasoning',{'mathematics':'mathematics','physics':'physics',
                    'data':'mathematics','engineering':'physics','general':'critic'}[domain],'critic']
            roles=list(dict.fromkeys(roles))
            team=preview_team(provider,model,objective,roles,cap)
            result.update(strategy='multi_role_review',model_preview=team)
            reasons.extend(['complexity_user_classified','multiple_perspectives_requested'])
        else:
            # Existing chat API supports at most 4096 requested output tokens.
            from omega_logos import _request
            cap=min(cap,4096)
            _request(provider,model,objective,cap)
            result.update(strategy='single_model',model_preview=dict(provider=provider,model=model,
                          question=objective,max_tokens=cap,maximum_calls=1,
                          total_requested_output_tokens=cap,model_called=False))
            reasons.append('bounded_single_call')
    result['requires_user_confirmation']=result['strategy'] in ('local_calculation','single_model','multi_role_review','recall_evidence')
    result['limitation']='Heuristic recommendation only; no measured optimality, monetary cap, automatic execution or model fit guarantee.'
    result['sha256']=hashlib.sha256(canonical(result).encode()).hexdigest()
    return result

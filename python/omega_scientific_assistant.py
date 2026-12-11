"""Structured scientific assistance; no solver execution, arbitrary code or model training."""
from collections import OrderedDict
from threading import RLock
import hashlib
import re
from omega_creation import SKILLS,design_goal
from omega_evidence import assess
from omega_oracle import audit_report
from omega_resources import MAX_CREDITS,PlanBudgetError
from omega_workbench import canonical,verify_report

MAX_VARIANTS=4
MAX_OBSERVATIONS=32

def _hash(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()

def _goal(goal):
    if not isinstance(goal,str) or goal not in SKILLS:
        raise ValueError('unsupported structured goal')
    return SKILLS[goal]

def diagnose_goal(goal,parameters,budget=MAX_CREDITS):
    spec=_goal(goal)
    if not isinstance(parameters,dict): raise ValueError('invalid goal parameters')
    canonical(parameters)
    required=set(spec['required']);allowed=required|set(spec['optional'])
    missing=sorted(required-set(parameters));unknown=sorted(set(parameters)-allowed)
    result=dict(goal=goal,missing=missing,unknown=unknown,
                optional_not_supplied=sorted(set(spec['optional'])-set(parameters)),
                ready=False,executed=False)
    if missing or unknown:
        result['reason']='parameter_contract'
    else:
        try:
            design=design_goal(goal,parameters,budget)
        except PlanBudgetError:
            result['reason']='credit_budget'
        except (ValueError,TypeError,ArithmeticError):
            result['reason']='invalid_parameter_values'
        else:
            result.update(ready=True,reason=None,design_sha256=design['sha256'],
                          operations=[b['operation'] for b in design['plan']],
                          credits=design['resources']['credits'])
    return result

def compare_designs(goal,variants,budget=MAX_CREDITS):
    """Compile alternatives separately; credit counts are not runtimes."""
    _goal(goal)
    if not isinstance(variants,list) or not 2<=len(variants)<=MAX_VARIANTS:
        raise ValueError('invalid variant count')
    canonical(variants)
    rows=[];seen=set()
    for index,p in enumerate(variants):
        if not isinstance(p,dict): raise ValueError('invalid variant parameters')
        fingerprint=_hash(p)
        if fingerprint in seen: raise ValueError('duplicate variant')
        seen.add(fingerprint)
        diagnostic=diagnose_goal(goal,p,budget)
        row=dict(index=index,parameters_sha256=fingerprint,diagnostic=diagnostic)
        if diagnostic['ready']:
            design=design_goal(goal,p,budget)
            row.update(rationale=design['rationale'],assumptions=design['assumptions'],
                       expected_checks=design['expected_checks'],plan=design['plan'])
        rows.append(row)
    result=dict(goal=goal,variants=rows,executed=False,selected_variant=None,
                selection_policy='user_review_required',
                comparison_scope='structural_credits_and_method_not_accuracy_or_speed')
    canonical(result)
    return result

def review_design(goal,parameters,envelope,criteria=None,budget=MAX_CREDITS):
    """Rebuild the design, bind it to an existing report, independently audit."""
    design=design_goal(goal,parameters,budget)
    if not verify_report(envelope) or envelope['report'].get('plan')!=design['plan']:
        raise ValueError('report does not match rebuilt design')
    audited=audit_report(envelope)
    threshold=assess(envelope,criteria) if criteria is not None else None
    all_pass=audited['all_operations_checked_and_pass']
    accepted=all_pass and (threshold is None or threshold['accepted'])
    state='verified_selected_claims' if accepted else (
        'failed_checks' if audited['summary']['fail'] or audited['summary']['execution_error']
        or (threshold is not None and not threshold['accepted']) else 'verification_incomplete')
    result=dict(schema=1,goal=goal,skill_version=design['skill_version'],
                design_sha256=design['sha256'],plan_sha256=_hash(design['plan']),
                report_sha256=envelope['sha256'],oracle_sha256=audited['sha256'],
                independent_summary=audited['summary'],threshold_assessment=threshold,
                state=state,eligible_for_memory=accepted,
                limitation='selected numerical claims only; not scientific validity or generalization')
    result['sha256']=_hash(result)
    return result

def retained_report(store,sha):
    if not isinstance(sha,str) or not re.fullmatch('[0-9a-f]{64}',sha):
        raise ValueError('invalid report fingerprint')
    for envelope in reversed(store.history('plan')):
        if envelope['sha256']==sha: return envelope
    raise ValueError('report not retained')

class ScientificMemory:
    """Session-only bounded evidence recall; no autonomous changes or training."""
    def __init__(self):
        self._rows=OrderedDict()
        self._lock=RLock()
    def observe(self,goal,parameters,envelope,criteria=None,budget=MAX_CREDITS):
        review=review_design(goal,parameters,envelope,criteria,budget)
        if not review['eligible_for_memory']:
            return dict(recorded=False,reason='independent_verification_required',review=review)
        # One observation per goal/design/report, regardless of repeated feedback.
        key=(goal,review['design_sha256'],review['report_sha256'])
        with self._lock:
            recorded=key not in self._rows
            if recorded:
                self._rows[key]=dict(goal=goal,design_sha256=review['design_sha256'],
                                     report_sha256=review['report_sha256'],
                                     review_sha256=review['sha256'],
                                     criteria_sha256=(review['threshold_assessment'] or {}).get('criteria_sha256'))
                while len(self._rows)>MAX_OBSERVATIONS: self._rows.popitem(last=False)
        return dict(recorded=recorded,reason=None if recorded else 'duplicate_observation',review=review)
    def recall(self,goal,parameters,budget=MAX_CREDITS):
        design=design_goal(goal,parameters,budget)
        with self._lock:
            matches=[dict(row) for row in reversed(self._rows.values())
                     if row['goal']==goal and row['design_sha256']==design['sha256']]
        return dict(goal=goal,design_sha256=design['sha256'],observations=matches,
                    observed_before=bool(matches),scope='session_exact_design_only',
                    maximum_observations=MAX_OBSERVATIONS,
                    recommendation='review_prior_verified_claims' if matches else 'no_verified_history',
                    automatic_selection=False,model_updated=False)
    def clear(self,confirm):
        if confirm is not True: raise ValueError('confirmation required')
        with self._lock:
            count=len(self._rows);self._rows.clear()
        return dict(removed=count)

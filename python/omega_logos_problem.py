"""Bounded, explicit scientific problem solving with independently checked evidence."""
import hashlib
import json
import re
from omega_catalog import catalog
from omega_logos import preview_proposal
from omega_atlas import analyze_plan
from omega_workbench import canonical,verify_report
from omega_resources import MAX_CREDITS
from omega_evidence import assess,COMPARISONS
from omega_oracle import audit_report,CHECKED_FIELDS,SUPPORTED

MAX_PROBLEM_BYTES=24000
MAX_ALTERNATIVES=4

def _digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()

def _text(value,limit):
    if not isinstance(value,str) or not value.strip() or len(value.encode())>limit:
        raise ValueError('invalid problem text')
    return value.strip()

def prepare_prompt(objective,modules):
    """Generate a local instruction draft, not an external request or a result."""
    objective=_text(objective,2048)
    if not isinstance(modules,list) or not 1<=len(modules)<=4 or any(not isinstance(m,str) for m in modules) or len(set(modules))!=len(modules):
        raise ValueError('invalid module selection')
    available={m['id']:m for m in catalog()['modules'] if m['operations']}
    if not set(modules)<=available.keys(): raise ValueError('unknown computational module')
    operations=[dict(operation=o['name'],required=[p['name'] for p in o['parameters'] if p['required']],
                     optional=[p['name'] for p in o['parameters'] if not p['required']],
                     example=o['example']) for m in modules for o in available[m]['operations']]
    instructions=(
        'Propose a scientific solution dossier, not an executed experiment. '
        'Return only a JSON object with objective and alternatives (2 to 4). '
        'Each alternative must contain id (unique simple identifier), title, assumptions (list of strings), '
        'plan (1 to 16 operations with exactly id, operation, parameters), and criteria (1 to 6 '
        'objects with operation_id, field, comparison (le/ge/eq), threshold (finite number)). '
        'Use only the registered operations provided. Criteria are prospective numerical targets, '
        'not observations. Do not invent measurements or claim validation. '
        'If the task cannot be represented or there is insufficient information, explain the limitation '
        'rather than fabricate a dossier. Include units and conditions in assumptions. '
        'Use comparable experimental conditions where possible. No code execution. '
        'User objective: '+json.dumps(objective,ensure_ascii=False)+'\n'
        'Available operation signatures and examples:\n'+json.dumps(operations,ensure_ascii=False,separators=(',',':')))
    if len(instructions.encode())>16384: raise ValueError('prompt budget exceeded; select fewer modules')
    return dict(prompt=instructions,modules=modules,operation_count=len(operations),
                sent=False,executed=False,independently_verified=False)

def _criteria(items,ids):
    if not isinstance(items,list) or not 1<=len(items)<=6: raise ValueError('invalid criterion count')
    seen=set()
    for c in items:
        if not isinstance(c,dict) or set(c)!={'operation_id','field','comparison','threshold'}:
            raise ValueError('invalid criterion fields')
        key,field,comparison,value=c['operation_id'],c['field'],c['comparison'],c['threshold']
        if not isinstance(key,str) or key not in ids or not isinstance(field,str) or len(field)>96 or not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*){0,3}',field):
            raise ValueError('invalid criterion target')
        if not isinstance(comparison,str) or comparison not in COMPARISONS or type(value) not in (int,float) or not -1e100<=value<=1e100:
            raise ValueError('invalid criterion comparison')
        signature=(key,field,comparison,value)
        if signature in seen: raise ValueError('duplicate criterion')
        seen.add(signature)

def _problem(problem,budget):
    if not isinstance(problem,dict) or set(problem)!={'objective','alternatives'}:
        raise ValueError('invalid problem schema')
    raw=canonical(problem)
    if len(raw.encode())>MAX_PROBLEM_BYTES: raise ValueError('problem byte limit')
    problem=json.loads(raw)
    _text(problem['objective'],2048)
    alternatives=problem['alternatives']
    if not isinstance(alternatives,list) or not 2<=len(alternatives)<=MAX_ALTERNATIVES:
        raise ValueError('invalid alternative count')
    names=set();plans=set();rows=[]
    for a in alternatives:
        if not isinstance(a,dict) or set(a)!={'id','title','assumptions','plan','criteria'}:
            raise ValueError('invalid alternative schema')
        key=a['id']
        if not isinstance(key,str) or not re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_-]{0,31}',key) or key in names:
            raise ValueError('invalid alternative id')
        names.add(key);_text(a['title'],160)
        assumptions=a['assumptions']
        if not isinstance(assumptions,list) or not 1<=len(assumptions)<=8: raise ValueError('invalid assumptions')
        for item in assumptions: _text(item,512)
        preview=preview_proposal(a['plan'],budget)
        plan=preview['plan'];fingerprint=_digest(plan)
        if fingerprint in plans: raise ValueError('duplicate alternative plan')
        plans.add(fingerprint)
        _criteria(a['criteria'],{b['id'] for b in plan})
        rows.append(dict(id=key,title=a['title'],plan_sha256=fingerprint,
                         resources=preview['resources'],analysis=analyze_plan(plan),
                         oracle_supported_operations=sum(b['operation'] in SUPPORTED for b in plan),
                         criteria_count=len(a['criteria'])))
    return problem,rows

def compare_problem(problem,budget=MAX_CREDITS):
    problem,rows=_problem(problem,budget)
    result=dict(schema=1,problem_sha256=_digest(problem),alternatives=rows,
                total_credits=sum(r['resources']['credits'] for r in rows),
                selected=None,executed=False,comparison_scope='structure_and_credits_only',
                independent_coverage_is_potential=True,scientific_validity_proven=False)
    canonical(result)
    return result

def review_problem(problem,reports,budget=MAX_CREDITS):
    """Compare supplied retained envelopes, without solver execution or promotion."""
    problem,_=_problem(problem,budget)
    alternatives=problem['alternatives']
    if not isinstance(reports,dict) or set(reports)!={a['id'] for a in alternatives}:
        raise ValueError('one report required per alternative')
    rows=[];seen=set()
    for a in alternatives:
        envelope=reports[a['id']]
        if not verify_report(envelope) or envelope['report'].get('plan')!=a['plan']:
            raise ValueError('report does not match alternative')
        sha=envelope['sha256']
        if sha in seen: raise ValueError('duplicate report')
        seen.add(sha)
        threshold=assess(envelope,a['criteria'])
        oracle=audit_report(envelope)
        origins={b['id']:b['operation'] for b in a['plan']}
        states={r['id']:r['status'] for r in oracle['records']}
        coverage=[]
        for check in threshold['checks']:
            c=check['criterion'];key=c['operation_id']
            supported=states[key]=='pass' and c['field'] in CHECKED_FIELDS.get(origins[key],set())
            coverage.append(dict(criterion=c,recorded_status=check['status'],observed=check['observed'],
                                 field_covered_by_passing_oracle=supported))
        rows.append(dict(id=a['id'],report_sha256=sha,oracle_sha256=oracle['sha256'],
                         recorded_criteria_met=threshold['accepted'],
                         all_operations_independently_checked_and_pass=oracle['all_operations_checked_and_pass'],
                         oracle_summary=oracle['summary'],criteria=coverage))
    result=dict(schema=1,problem_sha256=_digest(problem),alternatives=rows,selected=None,
                executed=False,scientific_validity_proven=False,
                limitation='Recorded thresholds and selected numerical checks; no scientific proof or automatic ranking.')
    canonical(result)
    return result

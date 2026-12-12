"""Explicit promotion of evaluation references, with per-case regression gates."""
import json
from contextlib import closing
from omega_genesis import _hash,_id
from omega_workbench import canonical
from omega_athena_evaluation import _rows as evaluation_rows
from omega_athena_acquisition import _guard
from omega_version import PRODUCT_VERSION

POLICY='athena_controlled_improvement_v1'
LIMIT=64

def _decision(records,active,seen,target,action):
    if action not in ('promote','rollback'):raise ValueError('invalid improvement action')
    _id(target)
    if target not in records or target==active:raise ValueError('missing or unchanged evaluation')
    b=records[target];a=records.get(active)
    if a and a['suite_sha256']!=b['suite_sha256']:raise ValueError('same evaluation suite required')
    if action=='rollback' and (not a or target not in seen):raise ValueError('rollback requires a previously active reference')
    regressions=[];improvements=[]
    if a:
        for x,y in zip(a['score']['cases'],b['score']['cases']):
            if x['passed'] and not y['passed']:regressions.append(x['id'])
            if not x['passed'] and y['passed']:improvements.append(x['id'])
    reasons=[]
    if action=='promote':
        if regressions:reasons.append('case_regression')
        if not b['score']['per_skill']['invalid_input_rejection']['passed']==b['score']['per_skill']['invalid_input_rejection']['total']:
            reasons.append('invalid_input_rejection_failed')
        if not b['score']['passed']:reasons.append('no_passing_cases')
    return dict(action=action,baseline=active,target=target,suite_sha256=b['suite_sha256'],
                target_version=b['product_version'],score_before=a['score']['passed'] if a else None,
                score_after=b['score']['passed'],total=b['score']['total'],
                regressions=regressions,improvements=improvements,reasons=reasons,admissible=not reasons)

def _event(revision,previous,decision):
    body=dict(policy=POLICY,revision=revision,previous=previous,decision=decision)
    return dict(**body,sha256=_hash(body))

def _state(db):
    rows=db.execute('SELECT revision,payload FROM athena_improvement_events ORDER BY revision LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('improvement revision limit')
    records={v['id']:v for v in evaluation_rows(db)}
    active=None;seen=set();events=[]
    for n,(revision,raw) in enumerate(rows,1):
        if revision!=n or not isinstance(raw,str) or len(raw.encode())>4096:raise ValueError('improvement revision sequence')
        v=json.loads(raw)
        if not isinstance(v,dict) or set(v)!={'policy','revision','previous','decision','sha256'}:raise ValueError('improvement event schema')
        d=v['decision']
        if not isinstance(d,dict):raise ValueError('improvement decision schema')
        rebuilt=_decision(records,active,seen,d.get('target'),d.get('action'))
        if not rebuilt['admissible'] or canonical(_event(n,events[-1]['sha256'] if events else None,rebuilt))!=raw:
            raise ValueError('improvement event integrity')
        active=rebuilt['target'];seen.add(active);events.append(v)
    return records,active,seen,events

def audit_improvement(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='athena_improvement_events'").fetchone():return 0
    return len(_state(db)[3])

def active_reference(store):
    with closing(store.connect()) as db,db:
        db.execute('BEGIN')
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='athena_improvement_events'").fetchone():return None
        records,active,seen,events=_state(db)
    if active is None:return None
    return dict(evaluation=active,revision_sha256=events[-1]['sha256'],
                product_version=records[active]['product_version'])

def _preview(db,target,action,expected_revision):
    if expected_revision is not None:_id(expected_revision)
    records,active,seen,events=_state(db)
    previous=events[-1]['sha256'] if events else None
    if previous!=expected_revision:raise ValueError('stale improvement revision')
    if len(events)>=LIMIT:raise ValueError('improvement registry full')
    decision=_decision(records,active,seen,target,action)
    event=_event(len(events)+1,previous,decision)
    reasons=list(decision['reasons'])
    if decision['target_version']!=PRODUCT_VERSION:reasons.append('evaluation_version_changed')
    return dict(event=event,admissible=not reasons,reasons=reasons,registered=False,
                model_weights_changed=False,source_code_changed=False)

class ImprovementStore:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS athena_improvement_events (revision INTEGER PRIMARY KEY,payload TEXT NOT NULL)')
    def preview(self,tuner,target,action,expected_revision):
        _guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');p=_preview(db,target,action,expected_revision)
        _guard(tuner);return p
    def register(self,tuner,target,action,expected_revision,expected_sha256,confirm):
        if confirm is not True:raise ValueError('explicit improvement authorization required')
        _id(expected_sha256);_guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');p=_preview(db,target,action,expected_revision)
            event=p['event']
            if not p['admissible'] or event['sha256']!=expected_sha256:raise ValueError('changed or inadmissible improvement')
            _guard(tuner)
            db.execute('INSERT INTO athena_improvement_events VALUES (?,?)',(event['revision'],canonical(event)))
        return dict(event=event,active=target,registered=True,automatic_promotion=False,
                    model_weights_changed=False,source_code_changed=False)
    def history(self,tuner):
        _guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');records,active,seen,events=_state(db)
        _guard(tuner)
        return dict(active=active,revision_sha256=events[-1]['sha256'] if events else None,
                    events=events,capacity=LIMIT,automatic_promotion=False)

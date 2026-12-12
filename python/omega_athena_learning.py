"""Controlled, versioned learning of independently checked local scientific results."""
import json
from contextlib import closing
from omega_genesis import _hash,_id
from omega_workbench import canonical,verify_report
from omega_oracle import audit_report,CHECKED_FIELDS
from omega_operations import bind_parameters
from omega_cpu_policy import check_admission

POLICY='athena_verified_learning_v1'
LIMIT=16
VERSIONS=64
# Start with small, directly verifiable numerical operations; no generalized claims.
ALLOWED=frozenset({'describe','dot','polynomial','rational_definite_integral'})

def _question(operation,parameters):
    if not isinstance(operation,str) or operation not in ALLOWED or not isinstance(parameters,dict):
        raise ValueError('unsupported learning question')
    if any(isinstance(v,dict) and '$ref' in v for v in parameters.values()):
        raise ValueError('dependent learning question')
    bind_parameters(operation,parameters)
    q=dict(operation=operation,parameters=parameters)
    if len(canonical(q).encode())>8192:raise ValueError('learning question budget')
    return json.loads(canonical(q))

def _build(envelope,operation_id):
    if not verify_report(envelope) or not isinstance(operation_id,str) or not 1<=len(operation_id)<=64:
        raise ValueError('invalid learning source')
    if len(canonical(envelope).encode())>24000:raise ValueError('source report budget')
    audit=audit_report(envelope)
    report=envelope['report'];matches=[(b,r,a) for b,r,a in zip(report['plan'],report['results'],audit['records']) if b['id']==operation_id]
    if len(matches)!=1:raise ValueError('operation not found')
    b,r,a=matches[0];q=_question(b['operation'],b['parameters'])
    if a['status']!='pass':raise ValueError('independent verification required')
    fields={k:r['result'][k] for k in sorted(CHECKED_FIELDS[b['operation']])}
    body=dict(policy=POLICY,question=q,topic=_hash(q),operation_id=operation_id,
              source=envelope,oracle_sha256=audit['sha256'],checks=a['checks'],answer=fields)
    return dict(**body,id=_hash(body))

def _read(key,raw):
    _id(key)
    if not isinstance(raw,str) or len(raw.encode())>48000:raise ValueError('learning record budget')
    v=json.loads(raw)
    if not isinstance(v,dict) or set(v)!={'policy','question','topic','operation_id','source','oracle_sha256','checks','answer','id'}:
        raise ValueError('learning record schema')
    rebuilt=_build(v['source'],v['operation_id'])
    if rebuilt['id']!=key or canonical(rebuilt)!=raw:raise ValueError('learning record integrity')
    return v

def _event(topic,revision,previous,target):
    body=dict(policy=POLICY,topic=topic,revision=revision,previous=previous,target=target)
    return dict(**body,sha256=_hash(body))

def _state(db):
    rows=db.execute('SELECT id,payload FROM athena_learning_candidates ORDER BY id LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('learning capacity exceeded')
    candidates={key:_read(key,raw) for key,raw in rows}
    events=db.execute('SELECT revision,payload FROM athena_learning_events ORDER BY revision LIMIT ?', (VERSIONS+1,)).fetchall()
    if len(events)>VERSIONS:raise ValueError('learning revision capacity')
    active={};history=[]
    for n,(revision,raw) in enumerate(events,1):
        if type(revision) is not int or revision!=n or not isinstance(raw,str) or len(raw.encode())>2048:raise ValueError('learning revision sequence')
        v=json.loads(raw)
        if not isinstance(v,dict) or set(v)!={'policy','topic','revision','previous','target','sha256'}:
            raise ValueError('learning revision schema')
        topic=_id(v['topic']);target=v['target'];previous=active.get(topic)
        if target is not None:
            if _id(target) not in candidates or candidates[target]['topic']!=topic:raise ValueError('learning revision target')
        if target==previous or canonical(_event(topic,n,previous,target))!=raw:raise ValueError('learning revision integrity')
        active[topic]=target;history.append(v)
    return candidates,active,history

def audit_learning(db):
    names={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('athena_learning_candidates','athena_learning_events')")}
    if not names:return 0
    if len(names)!=2:raise ValueError('incomplete learning schema')
    return len(_state(db)[0])

def _summary(v):
    return dict(id=v['id'],topic=v['topic'],question=v['question'],answer=v['answer'],
                source_sha256=v['source']['sha256'],oracle_sha256=v['oracle_sha256'],
                checks=v['checks'],scope='exact_question_selected_numerical_claims')

class LearningStore:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS athena_learning_candidates (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS athena_learning_events (revision INTEGER PRIMARY KEY,payload TEXT NOT NULL)')
    def preview(self,tuner,report_sha256,operation_id):
        _id(report_sha256);check_admission(tuner.snapshot())
        source=next((x for x in reversed(self.store.history('plan')) if x['sha256']==report_sha256),None)
        if source is None:raise ValueError('report not retained')
        v=_build(source,operation_id);check_admission(tuner.snapshot())
        return dict(**_summary(v),candidate_sha256=v['id'],registered=False,model_weights_changed=False)
    def register(self,tuner,report_sha256,operation_id,candidate_sha256,confirm):
        if confirm is not True:raise ValueError('explicit learning registration required')
        _id(candidate_sha256);check_admission(tuner.snapshot())
        source=next((x for x in reversed(self.store.history('plan')) if x['sha256']==report_sha256),None)
        if source is None:raise ValueError('report not retained')
        v=_build(source,operation_id)
        if v['id']!=candidate_sha256:raise ValueError('learning candidate changed')
        raw=canonical(v)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');candidates,active,history=_state(db)
            check_admission(tuner.snapshot())
            duplicate=v['id'] in candidates
            if not duplicate:
                if len(candidates)>=LIMIT:raise ValueError('learning registry full')
                db.execute('INSERT INTO athena_learning_candidates VALUES (?,?)',(v['id'],raw))
        return dict(**_summary(v),registered=True,duplicate=duplicate,active=active.get(v['topic'])==v['id'])
    def history(self,tuner):
        check_admission(tuner.snapshot())
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');c,a,h=_state(db)
        check_admission(tuner.snapshot())
        # Avoid returning all full answers or all source reports in one response.
        return dict(candidates=[dict(id=v['id'],topic=v['topic'],operation=v['question']['operation'],
                                      source_sha256=v['source']['sha256'],active=a.get(v['topic'])==v['id']) for v in c.values()],
                    revisions=h,capacity=LIMIT,revision_capacity=VERSIONS)
    def activate(self,tuner,topic,target,expected_active,confirm):
        if confirm is not True:raise ValueError('explicit learning activation required')
        _id(topic)
        if target is not None:_id(target)
        if expected_active is not None:_id(expected_active)
        check_admission(tuner.snapshot())
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');c,a,h=_state(db)
            if a.get(topic)!=expected_active:raise ValueError('stale active knowledge')
            if target is not None and (target not in c or c[target]['topic']!=topic):raise ValueError('candidate topic mismatch')
            if target==expected_active:raise ValueError('no knowledge change')
            if len(h)>=VERSIONS:raise ValueError('learning revision registry full')
            check_admission(tuner.snapshot())
            event=_event(topic,len(h)+1,expected_active,target)
            db.execute('INSERT INTO athena_learning_events VALUES (?,?)',(event['revision'],canonical(event)))
        return dict(event=event,active=target,model_weights_changed=False,automatic_activation=False)
    def recall(self,tuner,operation,parameters):
        q=_question(operation,parameters);topic=_hash(q)
        check_admission(tuner.snapshot())
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');c,a,h=_state(db)
        check_admission(tuner.snapshot())
        key=a.get(topic)
        return dict(topic=topic,found=key is not None,knowledge=_summary(c[key]) if key else None,
                    exact_input_match_only=True,solver_executed=False,model_weights_changed=False,
                    scientific_validity_proven=False)

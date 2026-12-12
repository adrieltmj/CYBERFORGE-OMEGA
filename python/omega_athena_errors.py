"""Bounded evidence-backed error lessons; advisory only, no automatic repair."""
import json
from contextlib import closing
from omega_genesis import _hash,_id
from omega_workbench import canonical,verify_report,validate_plan
from omega_oracle import audit_report,SUPPORTED
from omega_athena_acquisition import _guard

POLICY='athena_error_lessons_v1'
LIMIT=24

def _extract(envelope,operation_id):
    if not verify_report(envelope) or len(canonical(envelope).encode())>16000:
        raise ValueError('invalid or oversized report')
    if not isinstance(operation_id,str) or not 1<=len(operation_id)<=64:raise ValueError('invalid operation ID')
    audit=audit_report(envelope)
    for b,r in zip(envelope['report']['plan'],audit['records']):
        if b['id']!=operation_id:continue
        if b['operation'] not in SUPPORTED or any(isinstance(v,dict) and '$ref' in v for v in b['parameters'].values()):
            raise ValueError('unsupported or dependent lesson operation')
        return dict(operation=b['operation'],parameters=b['parameters'],
                    status=r['status'],checks=r['checks'],advice=r['advice'],oracle_sha256=audit['sha256'])
    raise ValueError('operation missing')

def _build(failure,failure_id,correction,correction_id):
    a=_extract(failure,failure_id);b=_extract(correction,correction_id)
    if a['status'] not in ('fail','execution_error') or b['status']!='pass' or a['operation']!=b['operation']:
        raise ValueError('observed failure and independently checked same-operation correction required')
    if failure['sha256']==correction['sha256']:raise ValueError('distinct reports required')
    same=canonical(a['parameters'])==canonical(b['parameters'])
    signature=_hash(dict(operation=a['operation'],parameters=a['parameters']))
    body=dict(policy=POLICY,signature=signature,failure=failure,failure_id=failure_id,
              correction=correction,correction_id=correction_id,diagnosis=a,verified_example=b,
              lesson_type='same_input_verified_result' if same else 'different_input_verified_example',
              cause_proven=False,automatic_repair=False)
    return dict(**body,id=_hash(body))

def _read(key,raw):
    _id(key)
    if not isinstance(raw,str) or len(raw.encode())>52000:raise ValueError('lesson byte budget')
    v=json.loads(raw)
    if not isinstance(v,dict) or not {'failure','failure_id','correction','correction_id'}<=set(v):
        raise ValueError('lesson schema')
    rebuilt=_build(v['failure'],v['failure_id'],v['correction'],v['correction_id'])
    if rebuilt['id']!=key or canonical(rebuilt)!=raw:raise ValueError('lesson integrity')
    return rebuilt

def _rows(db):
    rows=db.execute('SELECT id,payload FROM athena_error_lessons ORDER BY id LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('lesson capacity')
    return [_read(k,v) for k,v in rows]

def audit_errors(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='athena_error_lessons'").fetchone():return 0
    return len(_rows(db))

def _summary(v):
    return dict(id=v['id'],signature=v['signature'],operation=v['diagnosis']['operation'],
                observed_failure=v['diagnosis']['status'],lesson_type=v['lesson_type'],
                failure_sha256=v['failure']['sha256'],correction_sha256=v['correction']['sha256'],
                advice=v['diagnosis']['advice'],cause_proven=False,automatic_repair=False)

class ErrorLessons:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS athena_error_lessons (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    def _candidate(self,refs):
        if not isinstance(refs,dict) or set(refs)!={'failure_sha256','failure_id','correction_sha256','correction_id'}:
            raise ValueError('lesson references required')
        reports={r['sha256']:r for r in self.store.history('plan')}
        a=_id(refs['failure_sha256']);b=_id(refs['correction_sha256'])
        if a not in reports or b not in reports:raise ValueError('source report not retained')
        return _build(reports[a],refs['failure_id'],reports[b],refs['correction_id'])
    def preview(self,tuner,refs):
        _guard(tuner);v=self._candidate(refs);_guard(tuner)
        return dict(lesson=_summary(v),candidate_sha256=v['id'],registered=False)
    def register(self,tuner,refs,expected_sha256,confirm):
        if confirm is not True:raise ValueError('explicit error lesson registration required')
        _id(expected_sha256);_guard(tuner);v=self._candidate(refs)
        if v['id']!=expected_sha256:raise ValueError('lesson changed')
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');rows=_rows(db)
            duplicate=any(r['id']==v['id'] for r in rows);_guard(tuner)
            if not duplicate:
                if len(rows)>=LIMIT:raise ValueError('lesson registry full')
                db.execute('INSERT INTO athena_error_lessons VALUES (?,?)',(v['id'],canonical(v)))
        return dict(lesson=_summary(v),registered=True,duplicate=duplicate)
    def history(self,tuner):
        _guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');rows=_rows(db)
        _guard(tuner)
        return dict(lessons=[_summary(v) for v in rows],capacity=LIMIT)
    def read(self,tuner,key):
        _id(key);_guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');row=db.execute('SELECT payload FROM athena_error_lessons WHERE id=?',(key,)).fetchone()
            if row is None:raise ValueError('lesson missing')
            v=_read(key,row[0])
        _guard(tuner)
        return dict(lesson=v,scientific_truth_proven=False)
    def preflight(self,tuner,plan):
        q=validate_plan(plan);_guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');rows=_rows(db)
        warnings=[];skipped=[]
        for item in q:
            if any(isinstance(v,dict) and '$ref' in v for v in item['parameters'].values()):
                skipped.append(item['id']);continue
            sig=_hash(dict(operation=item['operation'],parameters=item['parameters']))
            matches=[_summary(v) for v in rows if v['signature']==sig]
            if matches:
                warnings.append(dict(operation_id=item['id'],operation=item['operation'],
                                     lesson_ids=[m['id'] for m in matches],
                                     observed_failures=sorted(set(m['observed_failure'] for m in matches))))
        _guard(tuner)
        return dict(warnings=warnings,skipped_dependent=skipped,known_error_matches=len(warnings),
                    exact_input_match_only=True,plan_sha256=_hash(q),plan_modified=False,
                    solver_executed=False,automatic_repair=False,guaranteed_error_free=False)

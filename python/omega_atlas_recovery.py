"""Explicit local scientific recovery checkpoints with transactional stage commits."""
import hashlib
import json
import re
import uuid
from contextlib import closing
from omega_atlas_contract import atlas_job_manifest
from omega_exchange import resolve_reference
from omega_operations import OPERATIONS, MAX_CREDITS
from omega_resources import enforce_budget, validate_budget
from omega_workbench import VERSION, canonical, run_plan, verify_report
from omega_report_check import valid_report_structure

LIMIT = 8
MAX_ATTEMPTS = 3
RECORD_BYTES = 65536
TERMINAL_ERRORS = ('invalid_stage','retry_limit','checkpoint_budget')


def _hash(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def _digest(value):
    if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{64}',value):
        raise ValueError('invalid recovery revision digest')
    return value


def _job_id(value):
    if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{32}',value):
        raise ValueError('invalid recovery ID')
    return value


def _encode(body):
    raw = canonical(body)
    if len(raw.encode())>RECORD_BYTES:
        raise ValueError('checkpoint byte budget exceeded')
    return raw,hashlib.sha256(raw.encode()).hexdigest()


def _report(body):
    report = {'version':VERSION,'plan':body['plan'],'results':body['results']}
    envelope = {'report':report,'sha256':_hash(report)}
    canonical(envelope)
    if not verify_report(envelope):
        raise ValueError('invalid recovered report')
    return envelope


def _validate(body):
    if (not isinstance(body,dict) or set(body)!={'schema','id','plan','manifest_sha256',
            'attempts','results','state','last_error','report_sha256'}
            or type(body['schema']) is not int or body['schema']!=1):
        raise ValueError('invalid recovery record')
    _job_id(body['id'])
    plan = body['plan']
    manifest = atlas_job_manifest(plan,[])['manifest']
    if body['manifest_sha256']!=manifest['sha256']:
        raise ValueError('recovery manifest mismatch')
    results,attempts,state,error = (body[k] for k in ('results','attempts','state','last_error'))
    if (not isinstance(results,list) or len(results)>len(plan)
            or not isinstance(attempts,list) or len(attempts)!=len(plan)
            or any(type(n) is not int or not 0<=n<=MAX_ATTEMPTS for n in attempts)):
        raise ValueError('invalid recovery progress')
    done = len(results)
    if done and not valid_report_structure({'version':VERSION,'plan':plan[:done],'results':results}):
        raise ValueError('invalid recovered prefix')
    if any(r['status']!='ok' or r['module']!=OPERATIONS[p['operation']][0]
           for p,r in zip(plan,results)) or any(n<1 for n in attempts[:done]):
        raise ValueError('invalid completed stage')
    if done==len(plan):
        if state!='completed' or error is not None or body['report_sha256']!=_report(body)['sha256']:
            raise ValueError('invalid completed checkpoint')
    else:
        n = attempts[done]
        if any(attempts[done+1:]) or body['report_sha256'] is not None:
            raise ValueError('unexpected future stage progress')
        if state=='pending':
            if n>=MAX_ATTEMPTS or error!=(None if n==0 else 'retryable_local_error'):
                raise ValueError('invalid pending checkpoint')
        elif state=='failed':
            if not n or error not in TERMINAL_ERRORS or (error=='retry_limit' and n!=MAX_ATTEMPTS):
                raise ValueError('invalid failed checkpoint')
        else:
            raise ValueError('invalid recovery state')


def verify_recovery_registry(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='atlas_recovery'").fetchone():
        return []
    rows = db.execute('SELECT id,payload,digest FROM atlas_recovery ORDER BY id LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:
        raise ValueError('recovery registry full')
    records,manifests = [],set()
    for key,raw,digest in rows:
        _digest(digest)
        if (not isinstance(raw,str) or len(raw.encode())>RECORD_BYTES
                or hashlib.sha256(raw.encode()).hexdigest()!=digest):
            raise ValueError('checkpoint checksum mismatch')
        body = json.loads(raw)
        if canonical(body)!=raw:
            raise ValueError('noncanonical recovery record')
        _validate(body)
        if body['id']!=key or body['manifest_sha256'] in manifests:
            raise ValueError('duplicate recovery manifest or ID mismatch')
        manifests.add(body['manifest_sha256'])
        records.append(dict(body,sha256=digest))
    return records


def _summary(r):
    return {'id':r['id'],'sha256':r['sha256'],'state':r['state'],
            'manifest_sha256':r['manifest_sha256'],'completed_stages':len(r['results']),
            'total_stages':len(r['plan']),'attempts':r['attempts'],
            'last_error':r['last_error'],'report_sha256':r['report_sha256'],
            'persisted':True,'exactly_once_execution_guaranteed':False}


class RecoveryRegistry:
    def __init__(self,store,*,budget=MAX_CREDITS):
        self.store = store
        self.budget = validate_budget(budget)
        with closing(store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS atlas_recovery (id TEXT PRIMARY KEY,payload TEXT NOT NULL,digest TEXT NOT NULL)')
            verify_recovery_registry(db)

    def create(self,plan):
        manifest = atlas_job_manifest(plan,[])['manifest']
        plan = json.loads(canonical(plan))
        enforce_budget(plan,self.budget)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            records = verify_recovery_registry(db)
            for r in records:
                if r['manifest_sha256']==manifest['sha256']:
                    return dict(_summary(r),already_registered=True)
            if len(records)>=LIMIT:
                raise ValueError('recovery registry full')
            body = {'schema':1,'id':uuid.uuid4().hex,'plan':plan,
                    'manifest_sha256':manifest['sha256'],'attempts':[0]*len(plan),
                    'results':[],'state':'pending','last_error':None,'report_sha256':None}
            _validate(body)
            raw,digest = _encode(body)
            db.execute('INSERT INTO atlas_recovery VALUES (?,?,?)',(body['id'],raw,digest))
        return dict(_summary(dict(body,sha256=digest)),already_registered=False)

    def list(self):
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN')
            return [_summary(r) for r in verify_recovery_registry(db)]

    def load(self,id):
        _job_id(id)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN')
            return self._find(db,id)

    @staticmethod
    def _find(db,id,expected=None):
        for r in verify_recovery_registry(db):
            if r['id']==id:
                if expected is not None and r['sha256']!=expected:
                    raise ValueError('recovery revision conflict')
                return r
        raise ValueError('recovery checkpoint not found')

    def advance(self,id,expected_sha256):
        """One explicit local step; crash rolls back uncommitted progress."""
        _job_id(id)
        _digest(expected_sha256)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            old = self._find(db,id,expected_sha256)
            if old['state']!='pending':
                raise ValueError('recovery checkpoint is terminal')
            body = {k:v for k,v in old.items() if k!='sha256'}
            enforce_budget(body['plan'],self.budget)
            body['attempts'] = old['attempts'][:]
            body['results'] = old['results'][:]
            i = len(body['results'])
            body['attempts'][i] += 1
            step = body['plan'][i]
            prior = {r['id']:r['result'] for r in body['results']}
            result = None
            try:
                params = {k:resolve_reference(v,prior) if isinstance(v,dict) and '$ref' in v else v
                          for k,v in step['parameters'].items()}
                single = [dict(step,parameters=params)]
                envelope = run_plan(single,budget=self.budget)
                if not verify_report(envelope) or envelope['report']['plan']!=single:
                    raise ValueError('invalid local step report')
                row = envelope['report']['results'][0]
                if row['status']!='ok' or row['module']!=OPERATIONS[step['operation']][0]:
                    raise ValueError('stage rejected')
                result = row
            except (ValueError,TypeError,ArithmeticError,RecursionError):
                body.update(state='failed',last_error='invalid_stage')
            except (RuntimeError,OSError):
                exhausted = body['attempts'][i]>=MAX_ATTEMPTS
                body.update(state='failed' if exhausted else 'pending',
                            last_error='retry_limit' if exhausted else 'retryable_local_error')
            final_report = None
            if result is not None:
                body['results'].append(result)
                body['last_error'] = None
                try:
                    if len(body['results'])==len(body['plan']):
                        final_report = _report(body)
                        body.update(state='completed',report_sha256=final_report['sha256'])
                    if len(_encode(body)[0].encode())>RECORD_BYTES-512:
                        raise ValueError('checkpoint reserve exceeded')
                except (ValueError,TypeError,ArithmeticError,RecursionError):
                    body['results'].pop()
                    body.update(state='failed',last_error='checkpoint_budget',report_sha256=None)
                    final_report = None
            _validate(body)
            raw,digest = _encode(body)
            if final_report is not None:
                self.store.save_in_transaction(db,'plan',final_report)
            db.execute('UPDATE atlas_recovery SET payload=?,digest=? WHERE id=?',(raw,digest,id))
        return _summary(dict(body,sha256=digest))

    def remove(self,id,expected_sha256):
        """Explicit discard; serialized against advancement in SQLite."""
        _job_id(id)
        _digest(expected_sha256)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            self._find(db,id,expected_sha256)
            db.execute('DELETE FROM atlas_recovery WHERE id=?',(id,))
        return {'removed':id}

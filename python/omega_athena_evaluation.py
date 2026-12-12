"""Reproducible local capability evaluation and same-suite regression comparison."""
import json
import random
import secrets
from contextlib import closing
from omega_genesis import _hash,_id
from omega_workbench import canonical,run_plan
from omega_oracle import audit_report
from omega_athena_acquisition import _guard
from omega_version import PRODUCT_VERSION

POLICY='athena_scientific_evaluation_v1'
LIMIT=16

def suite(seed,rounds):
    if type(seed) is not int or not 0<=seed<2**32 or type(rounds) is not int or not 1<=rounds<=2:
        raise ValueError('invalid evaluation budget')
    rng=random.Random(seed);plan=[];expected={}
    def add(op,p,expect='pass'):
        key='case'+str(len(plan)+1);plan.append(dict(id=key,operation=op,parameters=p));expected[key]=expect
    for _ in range(rounds):
        a,b,c=[rng.randint(1,9) for _ in range(3)]
        add('describe',dict(values=[a,b,c,-a]))
        add('dot',dict(left=[a,-b,c],right=[c,a,b]))
        add('polynomial',dict(coefficients=[a,-b,c],x=2))
        add('matrix_product',dict(left=[[a,b],[c,-a]],right=[[b,c],[a,b]],backend='python'))
        add('linear_system',dict(matrix=[[2,1],[1,2]],rhs=[2*a+b,a+2*b]))
        add('rational_definite_integral',dict(coefficients=[a,b,c],lower=0,upper=2))
        add('dot',dict(left=[a,b],right=[c]),'execution_error')
        add('certified_sqrt',dict(value=-a,decimal_places=8),'execution_error')
    return plan,expected

def preview(seed,rounds):
    plan,expected=suite(seed,rounds)
    body=dict(policy=POLICY,seed=seed,rounds=rounds,suite_sha256=_hash(dict(plan=plan,expected=expected)))
    return dict(**body,approval_sha256=_hash(body),cases=len(plan),plan=plan,expected=expected,executed=False)

def _score(envelope,seed,rounds):
    plan,expected=suite(seed,rounds)
    audit=audit_report(envelope)
    if canonical(envelope['report']['plan'])!=canonical(plan):raise ValueError('evaluation plan changed')
    cases=[]
    for r in audit['records']:
        key=r['id'];want=expected[key]
        cases.append(dict(id=key,operation=r['operation'],expected=want,observed=r['status'],
                          passed=r['status']==want,check_count=len(r['checks'])))
    domains={}
    for c in cases:
        key=c['operation'] if c['expected']=='pass' else 'invalid_input_rejection'
        d=domains.setdefault(key,dict(passed=0,total=0));d['total']+=1;d['passed']+=int(c['passed'])
    passed=sum(c['passed'] for c in cases)
    return dict(cases=cases,passed=passed,total=len(cases),all_passed=passed==len(cases),
                per_skill=domains,oracle_sha256=audit['sha256'])

def _build(seed,rounds,nonce,version,envelope):
    p=preview(seed,rounds)
    if not isinstance(nonce,str) or len(nonce)!=32 or any(c not in '0123456789abcdef' for c in nonce):raise ValueError('evaluation identity')
    if not isinstance(version,str) or not 1<=len(version)<=64:raise ValueError('version identity')
    if len(canonical(envelope).encode())>32000:raise ValueError('evaluation report budget')
    body=dict(policy=POLICY,seed=seed,rounds=rounds,suite_sha256=p['suite_sha256'],nonce=nonce,
              product_version=version,source=envelope,score=_score(envelope,seed,rounds),
              general_intelligence_measured=False,model_weights_changed=False)
    return dict(**body,id=_hash(body))

def _read(key,raw):
    _id(key)
    if not isinstance(raw,str) or len(raw.encode())>48000:raise ValueError('evaluation storage budget')
    v=json.loads(raw)
    if not isinstance(v,dict) or not {'seed','rounds','nonce','product_version','source'}<=set(v):raise ValueError('evaluation schema')
    rebuilt=_build(v['seed'],v['rounds'],v['nonce'],v['product_version'],v['source'])
    if rebuilt['id']!=key or canonical(rebuilt)!=raw:raise ValueError('evaluation integrity')
    return rebuilt

def _rows(db):
    rows=db.execute('SELECT id,payload FROM athena_evaluations ORDER BY id LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('evaluation capacity')
    return [_read(k,v) for k,v in rows]

def audit_evaluations(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='athena_evaluations'").fetchone():return 0
    return len(_rows(db))

def _summary(v):
    return dict(id=v['id'],suite_sha256=v['suite_sha256'],seed=v['seed'],rounds=v['rounds'],
                product_version=v['product_version'],score=v['score'],source_sha256=v['source']['sha256'],
                general_intelligence_measured=False)

class SelfEvaluation:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS athena_evaluations (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    def preview(self,tuner,seed,rounds):
        _guard(tuner);return preview(seed,rounds)
    def run(self,tuner,seed,rounds,approval_sha256,confirm,*,executor=run_plan):
        if confirm is not True:raise ValueError('explicit evaluation authorization required')
        p=preview(seed,rounds)
        if p['approval_sha256']!=approval_sha256:raise ValueError('evaluation approval mismatch')
        _guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN')
            if audit_evaluations(db)>=LIMIT:raise ValueError('evaluation registry full')
        _guard(tuner)
        envelope=executor(p['plan'],admission_guard=lambda _: _guard(tuner))
        _guard(tuner)
        v=_build(seed,rounds,secrets.token_hex(16),PRODUCT_VERSION,envelope)
        raw=canonical(v);_read(v['id'],raw)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            if audit_evaluations(db)>=LIMIT:raise ValueError('evaluation registry full')
            _guard(tuner);db.execute('INSERT INTO athena_evaluations VALUES (?,?)',(v['id'],raw))
        return dict(**_summary(v),persisted=True,automatic_retry=False)
    def history(self,tuner):
        _guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');rows=_rows(db)
        _guard(tuner)
        return dict(records=[dict(id=v['id'],suite_sha256=v['suite_sha256'],product_version=v['product_version'],
                                   passed=v['score']['passed'],total=v['score']['total']) for v in rows],capacity=LIMIT)
    def read(self,tuner,key):
        _id(key);_guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');r=db.execute('SELECT payload FROM athena_evaluations WHERE id=?',(key,)).fetchone()
            if r is None:raise ValueError('evaluation missing')
            v=_read(key,r[0])
        _guard(tuner);return dict(record=v)
    def compare(self,tuner,baseline,candidate):
        _id(baseline);_id(candidate)
        if baseline==candidate:raise ValueError('distinct evaluations required')
        _guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');rows={v['id']:v for v in _rows(db)}
        if baseline not in rows or candidate not in rows:raise ValueError('evaluation missing')
        a,b=rows[baseline],rows[candidate]
        if a['suite_sha256']!=b['suite_sha256']:raise ValueError('same suite required')
        changes=[dict(id=x['id'],operation=x['operation'],before=x['observed'],after=y['observed'],
                      change='regression' if x['passed'] else 'improvement')
                 for x,y in zip(a['score']['cases'],b['score']['cases']) if x['passed']!=y['passed']]
        _guard(tuner)
        return dict(baseline=baseline,candidate=candidate,suite_sha256=a['suite_sha256'],
                    score_before=a['score']['passed'],score_after=b['score']['passed'],changes=changes,
                    regressions=sum(x['change']=='regression' for x in changes),
                    improvements=sum(x['change']=='improvement' for x in changes),
                    general_intelligence_measured=False,automatic_promotion=False)

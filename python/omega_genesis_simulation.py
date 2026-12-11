"""Execute immutable numerical protocols, not empirical experiments."""
import json
import re
from fractions import Fraction
from contextlib import closing
from omega_genesis import _hash,_id
from omega_genesis_experiment import prepare_design
from omega_genesis_dimensions import evaluate_physical
from omega_cpu_policy import check_admission,AdmissionPaused
from omega_workbench import canonical

LIMIT=16
MAX_BYTES=524288
POLICY='exact_factorial_simulation_v1'

def _output(value):
    # Outputs can exceed the input parser's 128-decimal-digit budget.
    if not isinstance(value,str) or len(value)>1235 or not re.fullmatch(r'-?[0-9]+(?:/[1-9][0-9]*)?',value):
        raise ValueError('invalid rational output')
    q=Fraction(value)
    if str(q)!=value or max(q.numerator.bit_length(),q.denominator.bit_length())>2048:
        raise ValueError('invalid rational output')
    return q

def _body(protocol):
    return {k:protocol[k] for k in ('schema','design','model_sha256','dimensions_sha256','conditions','schedule')}

def _validate_protocol(protocol):
    p=prepare_design(protocol['design'])
    if protocol['id']!=p['id'] or canonical(_body(protocol))!=canonical(_body(p)):
        raise ValueError('protocol identity mismatch')
    return p

def _summarize(p,rows):
    design=p['design'];groups=[]
    for c in p['conditions']:
        matches=[r for r in rows if r['condition_id']==c['id']]
        ok=[r for r in matches if r['status']=='ok']
        complete=len(ok)==design['repetitions']
        values=None
        if complete:
            # Identical inputs in a deterministic model must reproduce exactly.
            complete=all(r['outputs']==ok[0]['outputs'] for r in ok)
            if complete:values=ok[0]['outputs']
        groups.append(dict(condition_id=c['id'],reference=c['reference'],
                           completed_runs=len(ok),expected_runs=design['repetitions'],
                           status='consistent' if complete else 'incomplete_or_inconsistent',
                           outputs=values))
    by_id={g['condition_id']:g for g in groups};checks=[]
    for c in design['criteria']:
        g=by_id[c['condition_id']];ref=by_id['c0'];out=c['output']
        observed=None
        if g['outputs'] is not None and (c['kind']=='value' or ref['outputs'] is not None):
            observed=_output(g['outputs'][out])
            if c['kind']=='difference_from_reference':observed-=_output(ref['outputs'][out])
        lo,hi,u=map(Fraction,(c['lower'],c['upper'],c['absolute_uncertainty']))
        if observed is None:
            status='inconclusive';interval=None
        else:
            left,right=observed-u,observed+u
            interval=[str(left),str(right)]
            if left>=lo and right<=hi:status='compatible'
            elif right<lo or left>hi:status='incompatible'
            else:status='inconclusive'
        checks.append(dict(criterion=c,unit=p['output_units'][out],
                           simulated_value=None if observed is None else str(observed),
                           declared_uncertainty_interval=interval,status=status))
    complete=all(g['status']=='consistent' for g in groups)
    status='inconclusive'
    if complete:
        if any(c['status']=='incompatible' for c in checks):status='numerically_incompatible'
        elif all(c['status']=='compatible' for c in checks):status='numerically_compatible'
    return dict(conditions=groups,criteria=checks,all_runs_complete=complete,
                successful_runs=sum(r['status']=='ok' for r in rows),planned_runs=len(rows),
                assessment=status)

def simulate(protocol,confirm,*,admit=None):
    if confirm is not True:raise ValueError('explicit simulation authorization required')
    p=_validate_protocol(protocol);d=p['design'];rows=[];paused=False
    for run in p['schedule']:
        row=dict(run,status='not_attempted',outputs=None)
        if not paused:
            try:
                if admit is not None:admit()
            except AdmissionPaused:
                paused=True
            else:
                r=evaluate_physical(d['model'],[run['inputs']],p['model_sha256'],
                                    p['dimensions_sha256'],True,d['hypothesis_id'])['rows'][0]
                row['status']=r['status']
                if r['status']=='ok':row['outputs']={k:r['outputs'][k] for k in d['outputs']}
        rows.append(row)
    result=dict(schema=1,policy=POLICY,protocol_id=p['id'],protocol=_body(p),rows=rows,
                summary=_summarize(p,rows),resource_paused=paused,
                evidence_kind='deterministic_model_simulation',independent_observations=0,
                uncertainty_estimated=False,independently_verified=False,
                empirical_validation=False,scientific_validity_proven=False,
                limitation='Compatibility applies only to the registered numerical model and criteria. Declared uncertainty is not statistical inference; deterministic repeats are not independent samples.')
    result['sha256']=_hash(result)
    if len(canonical(result).encode())>MAX_BYTES:raise ValueError('simulation record size budget')
    return result

def validate_simulation(record):
    fields={'schema','policy','protocol_id','protocol','rows','summary','resource_paused',
            'evidence_kind','independent_observations','uncertainty_estimated','independently_verified',
            'empirical_validation','scientific_validity_proven','limitation','sha256'}
    if not isinstance(record,dict) or set(record)!=fields or len(canonical(record).encode())>MAX_BYTES:
        raise ValueError('invalid simulation record')
    raw=dict(record);key=raw.pop('sha256')
    if _hash(raw)!=key or type(record['schema']) is not int or record['schema']!=1 or record['policy']!=POLICY:
        raise ValueError('simulation identity mismatch')
    body=record['protocol']
    if not isinstance(body,dict) or set(body)!={'schema','design','model_sha256','dimensions_sha256','conditions','schedule'}:
        raise ValueError('invalid protocol snapshot')
    p=_validate_protocol(dict(body,id=record['protocol_id']))
    rows=record['rows']
    if not isinstance(rows,list) or len(rows)!=len(p['schedule']):raise ValueError('invalid simulation rows')
    paused=False
    for run,r in zip(p['schedule'],rows):
        if not isinstance(r,dict) or set(r)!=set(run)|{'status','outputs'} or any(r[k]!=v for k,v in run.items()):
            raise ValueError('simulation schedule mismatch')
        status=r['status']
        if paused and status!='not_attempted':raise ValueError('invalid resumed record')
        if status=='not_attempted':paused=True
        if status=='ok':
            if not isinstance(r['outputs'],dict) or set(r['outputs'])!=set(p['design']['outputs']):
                raise ValueError('invalid outputs')
            for v in r['outputs'].values():_output(v)
        elif status not in ('not_attempted','undefined_or_budget_exceeded') or r['outputs'] is not None:
            raise ValueError('invalid simulation row status')
    if record['resource_paused'] is not paused or record['summary']!=_summarize(p,rows):
        raise ValueError('simulation summary mismatch')
    if record['evidence_kind']!='deterministic_model_simulation' or type(record['independent_observations']) is not int or record['independent_observations']!=0 or any(record[k] is not False for k in ('uncertainty_estimated','independently_verified','empirical_validation','scientific_validity_proven')):
        raise ValueError('invalid evidence classification')
    return record

def audit_simulations(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='omega_genesis_simulation'").fetchone():return 0
    rows=db.execute('SELECT id,payload FROM omega_genesis_simulation LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('simulation retention exceeded')
    for key,raw in rows:
        if not isinstance(raw,str) or len(raw.encode())>MAX_BYTES:raise ValueError('simulation record size')
        r=validate_simulation(json.loads(raw))
        if r['sha256']!=key or canonical(r)!=raw:raise ValueError('simulation identity mismatch')
    return len(rows)

class SimulationStore:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_genesis_simulation (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    def run(self,experiments,tuner,key,confirm):
        if confirm is not True:raise ValueError('explicit simulation authorization required')
        protocol=experiments.get(key)
        check_admission(tuner.snapshot())
        record=simulate(protocol,True,admit=lambda:check_admission(tuner.snapshot()))
        raw=canonical(record);sha=record['sha256']
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');count=audit_simulations(db)
            old=db.execute('SELECT payload FROM omega_genesis_simulation WHERE id=?',(sha,)).fetchone()
            if old is None:
                if count>=LIMIT:return dict(record=record,saved=False,duplicate=False)
                db.execute('INSERT INTO omega_genesis_simulation VALUES (?,?)',(sha,raw))
            elif old[0]!=raw:raise ValueError('simulation identity conflict')
        return dict(record=record,saved=True,duplicate=old is not None)
    def get(self,key):
        _id(key)
        with closing(self.store.connect()) as db:
            row=db.execute('SELECT payload FROM omega_genesis_simulation WHERE id=?',(key,)).fetchone()
        if row is None:raise ValueError('simulation not found')
        r=validate_simulation(json.loads(row[0]))
        if r['sha256']!=key or canonical(r)!=row[0]:raise ValueError('simulation identity mismatch')
        return r
    def history(self):
        with closing(self.store.connect()) as db:
            audit_simulations(db)
            rows=db.execute('SELECT payload FROM omega_genesis_simulation ORDER BY id').fetchall()
        out=[]
        for raw, in rows:
            r=json.loads(raw)
            out.append(dict(id=r['sha256'],protocol_id=r['protocol_id'],
                            title=r['protocol']['design']['title'],summary=r['summary']['assessment'],
                            successful_runs=r['summary']['successful_runs'],planned_runs=r['summary']['planned_runs']))
        return dict(records=out,capacity=LIMIT)
    def remove(self,key,confirm):
        _id(key)
        if confirm is not True:raise ValueError('explicit removal required')
        with closing(self.store.connect()) as db,db:
            if not db.execute('DELETE FROM omega_genesis_simulation WHERE id=?',(key,)).rowcount:
                raise ValueError('simulation not found')
        return dict(removed=key,backups_removed=False)

"""Replay archived simulation protocols with the current numerical engine."""
import json
import sys
from contextlib import closing
from omega_genesis import _hash,_id
from omega_genesis_simulation import simulate,validate_simulation
from omega_cpu_policy import check_admission
from omega_workbench import canonical

LIMIT=8
MAX_BYTES=1100000
POLICY='genesis_same_engine_replay_v1'

def _comparison(source,replay):
    if source['protocol_id']!=replay['protocol_id'] or canonical(source['protocol'])!=canonical(replay['protocol']):
        raise ValueError('replay protocol mismatch')
    rows=[]
    for a,b in zip(source['rows'],replay['rows']):
        if a['status']=='not_attempted':
            status='source_not_attempted'
        elif b['status']=='not_attempted':
            status='replay_not_attempted'
        elif a['status']!=b['status'] or a['outputs']!=b['outputs']:
            status='mismatch'
        elif a['status']=='ok':
            status='exact_match'
        else:
            # Matching a failure is not reproducing a valid numerical output.
            status='same_failure'
        rows.append(dict(run_id=a['run_id'],condition_id=a['condition_id'],status=status,
                         original_status=a['status'],replay_status=b['status']))
    counts={k:sum(x['status']==k for x in rows) for k in
            ('exact_match','mismatch','same_failure','source_not_attempted','replay_not_attempted')}
    full=counts['exact_match']==len(rows)
    status='divergence_detected' if counts['mismatch'] else ('reproduced_exactly' if full else 'inconclusive')
    return dict(rows=rows,counts=counts,conclusion=status,all_outputs_reproduced=full,
                original_assessment=source['summary']['assessment'],replay_assessment=replay['summary']['assessment'],
                assessments_equal=source['summary']['assessment']==replay['summary']['assessment'])

def reproduce(source,confirm,*,admit=None):
    if confirm is not True:raise ValueError('explicit replay authorization required')
    validate_simulation(source)
    protocol=dict(source['protocol'],id=source['protocol_id'])
    replay=simulate(protocol,True,admit=admit)
    result=dict(schema=1,policy=POLICY,source=source,replay=replay,
                comparison=_comparison(source,replay),
                replay_runtime=dict(python=sys.version.split()[0],implementation=sys.implementation.name),
                same_engine_reexecution=True,independent_implementation=False,
                original_runtime_known=False,empirical_validation=False,
                scientific_validity_proven=False,
                limitation='Current engine replay checks numerical reproducibility only. It does not establish original runtime, authenticity, independent implementation agreement or empirical truth.')
    result['sha256']=_hash(result)
    if len(canonical(result).encode())>MAX_BYTES:raise ValueError('replay dossier byte budget')
    return result

def validate_dossier(record):
    if not isinstance(record,dict) or set(record)!={'schema','policy','source','replay','comparison','replay_runtime','same_engine_reexecution','independent_implementation','original_runtime_known','empirical_validation','scientific_validity_proven','limitation','sha256'}:
        raise ValueError('invalid reproducibility dossier')
    if len(canonical(record).encode())>MAX_BYTES:raise ValueError('replay dossier byte budget')
    body=dict(record);key=body.pop('sha256')
    if _hash(body)!=key or type(record['schema']) is not int or record['schema']!=1 or record['policy']!=POLICY:
        raise ValueError('replay dossier identity mismatch')
    validate_simulation(record['source']);validate_simulation(record['replay'])
    if record['comparison']!=_comparison(record['source'],record['replay']):
        raise ValueError('replay conclusion mismatch')
    if record['same_engine_reexecution'] is not True or any(record[k] is not False for k in ('independent_implementation','original_runtime_known','empirical_validation','scientific_validity_proven')):
        raise ValueError('invalid validation classification')
    runtime=record['replay_runtime']
    if not isinstance(runtime,dict) or set(runtime)!={'python','implementation'} or any(not isinstance(v,str) or not 1<=len(v)<=128 for v in runtime.values()):
        raise ValueError('invalid runtime metadata')
    return record

def _read(key,raw):
    _id(key)
    if not isinstance(raw,str) or len(raw.encode())>MAX_BYTES:raise ValueError('replay storage budget')
    r=validate_dossier(json.loads(raw))
    if r['sha256']!=key or canonical(r)!=raw:raise ValueError('replay storage identity mismatch')
    return r

def audit_reproducibility(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='omega_genesis_replay'").fetchone():return 0
    rows=db.execute('SELECT id,payload FROM omega_genesis_replay LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('replay retention exceeded')
    for key,raw in rows:_read(key,raw)
    return len(rows)

def _summary(record):
    return dict(id=record['sha256'],source_sha256=record['source']['sha256'],
                replay_sha256=record['replay']['sha256'],
                protocol_id=record['source']['protocol_id'],
                title=record['source']['protocol']['design']['title'],
                comparison=record['comparison'],replay_runtime=record['replay_runtime'],
                same_engine_reexecution=True,independent_implementation=False,
                empirical_validation=False,scientific_validity_proven=False,
                resource_paused=record['replay']['resource_paused'])

class ReproducibilityStore:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_genesis_replay (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    def run(self,simulations,tuner,key,confirm):
        if confirm is not True:raise ValueError('explicit replay authorization required')
        source=simulations.get(key)
        check_admission(tuner.snapshot())
        record=reproduce(source,True,admit=lambda:check_admission(tuner.snapshot()))
        sha=record['sha256'];raw=canonical(record)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');count=audit_reproducibility(db)
            existing=db.execute('SELECT payload FROM omega_genesis_replay WHERE id=?',(sha,)).fetchone()
            if existing is None:
                if count>=LIMIT:return dict(report=_summary(record),saved=False,duplicate=False)
                db.execute('INSERT INTO omega_genesis_replay VALUES (?,?)',(sha,raw))
            elif existing[0]!=raw:raise ValueError('replay identity conflict')
        return dict(report=_summary(record),saved=True,duplicate=existing is not None)
    def get(self,key):
        _id(key)
        with closing(self.store.connect()) as db:
            row=db.execute('SELECT payload FROM omega_genesis_replay WHERE id=?',(key,)).fetchone()
        if row is None:raise ValueError('replay dossier not found')
        return _read(key,row[0])
    def history(self):
        with closing(self.store.connect()) as db:
            audit_reproducibility(db)
            rows=db.execute('SELECT payload FROM omega_genesis_replay ORDER BY id').fetchall()
        return dict(records=[_summary(json.loads(raw)) for raw, in rows],capacity=LIMIT)
    def remove(self,key,confirm):
        _id(key)
        if confirm is not True:raise ValueError('explicit removal required')
        with closing(self.store.connect()) as db,db:
            if not db.execute('DELETE FROM omega_genesis_replay WHERE id=?',(key,)).rowcount:
                raise ValueError('replay dossier not found')
        return dict(removed=key,backups_removed=False)

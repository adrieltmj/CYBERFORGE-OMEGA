"""Bounded incremental dense learning with replay, validation gates and version selection."""
import json
import math
import random
import secrets
from contextlib import closing
from omega_genesis import _hash,_id
from omega_workbench import canonical
from omega_cpu_policy import check_admission,AdmissionPaused
from omega_prometheus_extreme import validate_artifact,prepare_training,_count,_widths,_metrics
from prometheus_deep import DenseNetwork
from prometheus_math import Adam,finite

POLICY='dense_continual_replay_v1'
LIMIT=4
VERSIONS=5
MAX_BYTES=300000
OLD_LOSS_TOLERANCE=.05

def seal(record):
    r=dict(record);r.pop('sha256',None);r['sha256']=_hash(r)
    if len(canonical(r).encode())>MAX_BYTES:raise ValueError('continual record byte budget')
    return r

def _version(v):
    return dict(**v,id=_hash(v))

def _gate(before,after,datasets):
    checks=[]
    for i,key in enumerate(datasets):
        a,b=before[key],after[key]
        passed=(b['accuracy']>=a['accuracy'] and
                (b['cross_entropy']<a['cross_entropy'] if i==len(datasets)-1
                 else b['cross_entropy']<=a['cross_entropy']+OLD_LOSS_TOLERANCE))
        checks.append(dict(dataset_id=key,role='new' if i==len(datasets)-1 else 'retained',passed=passed))
    return checks

def validate_track(r):
    if not isinstance(r,dict) or set(r)!={'schema','policy','job_id','base_artifact','widths','versions','active','sha256'}:
        raise ValueError('invalid continual track')
    if type(r['schema']) is not int or r['schema']!=1 or r['policy']!=POLICY or seal(r)['sha256']!=r['sha256']:
        raise ValueError('track identity mismatch')
    _id(r['job_id']);a=validate_artifact(r['base_artifact']);w=_widths(r['widths'])
    if a['widths']!=w or not a['training_complete']:raise ValueError('invalid baseline')
    versions=r['versions']
    if not isinstance(versions,list) or not 1<=len(versions)<=VERSIONS:raise ValueError('version capacity')
    seen={}
    for i,v in enumerate(versions):
        if not isinstance(v,dict) or set(v)!={'id','parent','datasets','weights','training_sha256','before','after','checks','settings'}:
            raise ValueError('version schema')
        body=dict(v);key=body.pop('id');_id(key)
        if _hash(body)!=key or key in seen:raise ValueError('version identity')
        ds=v['datasets']
        if not isinstance(ds,list) or not 1<=len(ds)<=VERSIONS or len(set(ds))!=len(ds):raise ValueError('dataset lineage')
        for d in ds:_id(d)
        if not isinstance(v['weights'],list) or len(v['weights'])!=_count(w):raise ValueError('version weights')
        for x in v['weights']:finite(x)
        if i==0:
            if v['parent'] is not None or len(ds)!=1 or v['weights']!=a['weights'] or v['training_sha256']!=a['training_sha256'] or any(v[k] is not None for k in ('before','after','checks','settings')):
                raise ValueError('baseline mismatch')
        else:
            parent=seen.get(v['parent'])
            if parent is None or ds[:-1]!=parent['datasets']:raise ValueError('version parent mismatch')
            _id(v['training_sha256'])
            if not isinstance(v['settings'],dict) or set(v['settings'])!={'epochs','batch_size','rate','seed'}:raise ValueError('version settings')
            for metrics in (v['before'],v['after']):
                if not isinstance(metrics,dict) or set(metrics)!=set(ds):raise ValueError('metric keys')
                for m in metrics.values():
                    if not isinstance(m,dict) or set(m)!={'cross_entropy','accuracy','rows'} or finite(m['cross_entropy'])<0 or not 0<=finite(m['accuracy'])<=1 or type(m['rows']) is not int or not 1<=m['rows']<=32:
                        raise ValueError('invalid validation metric')
            if v['checks']!=_gate(v['before'],v['after'],ds) or not all(x['passed'] for x in v['checks']):
                raise ValueError('version failed validation gate')
        seen[key]=v
    if r['active'] not in seen:raise ValueError('active version missing')
    return r

def _active(r):
    return next(v for v in r['versions'] if v['id']==r['active'])

def _compatible(d,w):
    if not d['local_dense_compatible'] or d['feature_width']!=w[0] or len(d['classes'])!=w[-1]:
        raise ValueError('incompatible numeric corpus')

def _prepare(track,datasets,new_dataset,settings):
    validate_track(track)
    if len(track['versions'])>=VERSIONS:raise ValueError('version capacity reached')
    if not isinstance(settings,dict) or set(settings)!={'epochs','batch_size','rate','seed'}:
        raise ValueError('invalid improvement settings')
    parent=_active(track);keys=parent['datasets']+[_id(new_dataset)]
    if len(set(keys))!=len(keys):raise ValueError('dataset already in active lineage')
    records=[datasets.get(k) for k in keys]
    root=records[0];a=track['base_artifact']
    if a['training_data_sha256']!=root['partition_sha256']['train'] or a['validation_data_sha256']!=root['partition_sha256']['validation']:
        raise ValueError('baseline corpus binding mismatch')
    all_inputs=set();train=[];validation=[];groups={}
    for key,d in zip(keys,records):
        _compatible(d,track['widths'])
        # Check all partitions for exact overlap, but never score test rows
        # or include them in optimizer inputs.
        for part in d['partitions'].values():
            for row in part:
                x=tuple(row['features'])
                if x in all_inputs:raise ValueError('cross-corpus feature overlap')
                all_inputs.add(x)
        train.extend(d['partitions']['train']);validation.extend(d['partitions']['validation'])
        groups[key]=d['partitions']['validation']
    p=prepare_training(dict(widths=track['widths'],seed=settings['seed'],shuffle_seed=settings['seed'],
                            epochs=settings['epochs'],batch_size=settings['batch_size'],rate=settings['rate'],
                            train=train,validation=validation))
    body=dict(schema=1,policy=POLICY,job_id=track['job_id'],track_sha256=track['sha256'],
              parent=parent['id'],datasets=keys,settings=dict(settings),
              training_sha256=p['training_sha256'])
    report=dict(**body,improvement_sha256=_hash(body),replay_rows=sum(len(d['partitions']['train']) for d in records[:-1]),
                new_rows=len(records[-1]['partitions']['train']),validation_rows=len(validation),
                work_units=p['work_units'],old_loss_tolerance=OLD_LOSS_TOLERANCE,
                executed=False,test_used_for_selection=False,automatic_activation=False)
    return report,p['specification'],groups

def _compute(parent,spec,groups,admit):
    m=DenseNetwork(spec['widths']);m.parameters=parent['weights'][:]
    before=after=None
    steps=0
    try:
        before={k:_metrics(m,rows,admit) for k,rows in groups.items()}
        opt=Adam(len(m.parameters),rate=spec['rate']);rng=random.Random(spec['shuffle_seed'])
        order=list(range(len(spec['train'])))
        for _ in range(spec['epochs']):
            rng.shuffle(order)
            for start in range(0,len(order),spec['batch_size']):
                ids=order[start:start+spec['batch_size']];g=[0.]*len(m.parameters)
                for i in ids:
                    admit();r=spec['train'][i];_,grad=m._graph(r['features'],r['label'])
                    g=[finite(x+y) for x,y in zip(g,grad)]
                admit();m.parameters=opt.step(m.parameters,[x/len(ids) for x in g]);steps+=1
        after={k:_metrics(m,rows,admit) for k,rows in groups.items()}
    except AdmissionPaused:
        return dict(before=before,after=None,steps=steps,paused=True,weights=None)
    return dict(before=before,after=after,steps=steps,paused=False,weights=m.parameters[:])

def _read(key,raw):
    _id(key)
    if not isinstance(raw,str) or len(raw.encode())>MAX_BYTES:raise ValueError('track storage budget')
    r=validate_track(json.loads(raw))
    if r['job_id']!=key or canonical(r)!=raw:raise ValueError('track storage identity')
    return r

def audit_continual(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='omega_neural_continual'").fetchone():return 0
    rows=db.execute('SELECT id,payload FROM omega_neural_continual LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('track retention exceeded')
    for k,raw in rows:_read(k,raw)
    return len(rows)

def summary(r):
    return dict(job_id=r['job_id'],sha256=r['sha256'],widths=r['widths'],active=r['active'],
                versions=[{k:v[k] for k in ('id','parent','datasets','before','after','checks')} for v in r['versions']],
                capacity=VERSIONS)

class ContinualStore:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_neural_continual (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    def start(self,neural,datasets,artifact_id,dataset_id,confirm):
        if confirm is not True:raise ValueError('explicit track creation required')
        a=neural.get(artifact_id);d=datasets.get(dataset_id)
        _compatible(d,a['widths'])
        if not a['training_complete'] or a['training_data_sha256']!=d['partition_sha256']['train'] or a['validation_data_sha256']!=d['partition_sha256']['validation']:
            raise ValueError('complete baseline bound to corpus required')
        v=_version(dict(parent=None,datasets=[dataset_id],weights=a['weights'],training_sha256=a['training_sha256'],
                        before=None,after=None,checks=None,settings=None))
        r=seal(dict(schema=1,policy=POLICY,job_id=secrets.token_hex(32),base_artifact=a,
                    widths=a['widths'],versions=[v],active=v['id']))
        validate_track(r)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            if audit_continual(db)>=LIMIT:raise ValueError('continual registry full')
            db.execute('INSERT INTO omega_neural_continual VALUES (?,?)',(r['job_id'],canonical(r)))
        return summary(r)
    def get(self,key):
        _id(key)
        with closing(self.store.connect()) as db:
            row=db.execute('SELECT payload FROM omega_neural_continual WHERE id=?',(key,)).fetchone()
        if row is None:raise ValueError('track not found')
        return _read(key,row[0])
    def history(self):
        with closing(self.store.connect()) as db:
            db.execute('BEGIN');audit_continual(db)
            rows=db.execute('SELECT id,payload FROM omega_neural_continual ORDER BY id').fetchall()
        return dict(records=[summary(_read(k,raw)) for k,raw in rows],capacity=LIMIT)
    def preview(self,datasets,key,new_dataset,settings):
        return _prepare(self.get(key),datasets,new_dataset,settings)[0]
    def _replace(self,old,new):
        validate_track(new)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('UPDATE omega_neural_continual SET payload=? WHERE id=? AND payload=?',
                          (canonical(new),old['job_id'],canonical(old))).rowcount!=1:
                raise ValueError('track changed concurrently')
    def run(self,datasets,tuner,key,new_dataset,settings,improvement_sha256,confirm):
        if confirm is not True:raise ValueError('explicit improvement authorization required')
        old=self.get(key);p,s,groups=_prepare(old,datasets,new_dataset,settings)
        if p['improvement_sha256']!=improvement_sha256:raise ValueError('improvement configuration changed')
        gate=lambda:check_admission(tuner.snapshot());gate()
        candidate=_compute(_active(old),s,groups,gate)
        checks=[];saved=None
        if not candidate['paused']:
            checks=_gate(candidate['before'],candidate['after'],p['datasets'])
            if all(c['passed'] for c in checks):
                v=_version(dict(parent=old['active'],datasets=p['datasets'],weights=candidate['weights'],
                                training_sha256=p['training_sha256'],before=candidate['before'],after=candidate['after'],
                                checks=checks,settings=p['settings']))
                if any(x['id']==v['id'] for x in old['versions']):saved=v['id']
                else:
                    new=seal(dict(old,versions=old['versions']+[v]));self._replace(old,new);saved=v['id']
        report=dict(improvement_sha256=improvement_sha256,before=candidate['before'],after=candidate['after'],
                    optimizer_steps=candidate['steps'],resource_paused=candidate['paused'],checks=checks,
                    saved_version=saved,active_unchanged=True,optimizer_reinitialized=True,
                    test_used_for_selection=False,forgetting_eliminated=False,remote_called=False,
                    limitation='Replay and validation gates mitigate measured regressions only. Repeated validation selection can overfit; corpus provenance and class semantics are not verified.')
        report['sha256']=_hash(report);return report
    def activate(self,key,version,expected_sha256,confirm):
        if confirm is not True:raise ValueError('explicit version activation required')
        old=self.get(key)
        if old['sha256']!=expected_sha256:raise ValueError('stale track')
        if not any(v['id']==version for v in old['versions']):raise ValueError('unknown version')
        new=seal(dict(old,active=version));self._replace(old,new);return summary(new)
    def predict(self,key,rows):
        r=self.get(key);v=_active(r)
        if not isinstance(rows,list) or not 1<=len(rows)<=32:raise ValueError('prediction rows')
        m=DenseNetwork(r['widths']);m.parameters=v['weights'][:]
        probs=[m.predict(row) for row in rows]
        return dict(version=v['id'],probabilities=probs,
                    classes=[max(range(len(p)),key=p.__getitem__) for p in probs],calibrated=False)
    def remove(self,key,expected_sha256,confirm):
        if confirm is not True:raise ValueError('explicit removal required')
        r=self.get(key)
        if r['sha256']!=expected_sha256:raise ValueError('stale track')
        with closing(self.store.connect()) as db,db:
            if db.execute('DELETE FROM omega_neural_continual WHERE id=? AND payload=?',(key,canonical(r))).rowcount!=1:
                raise ValueError('track changed concurrently')
        return dict(removed=key,backups_removed=False)

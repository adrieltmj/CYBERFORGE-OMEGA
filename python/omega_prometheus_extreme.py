"""Local bounded dense neural training, with explicit consent and weights-only export."""
import json
import math
import random
from contextlib import closing
from prometheus_deep import DenseNetwork
from prometheus_math import Adam,finite
from omega_genesis import _hash,_id
from omega_workbench import canonical
from omega_cpu_policy import AdmissionPaused,check_admission

POLICY='dense_adam_cpu_v1'
MAX_WORK=500000
LIMIT=12
MAX_ARTIFACT_BYTES=65536

def _widths(widths):
    if not isinstance(widths,list) or not 2<=len(widths)<=5 or any(type(w) is not int or not 1<=w<=16 for w in widths) or widths[-1]<2:
        raise ValueError('invalid dense architecture')
    return widths[:]

def _count(widths):
    return sum((a+1)*b for a,b in zip(widths,widths[1:]))

def _dataset(data,widths,limit,seen):
    if not isinstance(data,list) or not 2<=len(data)<=limit:raise ValueError('invalid dataset count')
    out=[]
    for r in data:
        if not isinstance(r,dict) or set(r)!={'features','label'}:raise ValueError('invalid dataset row')
        x=r['features'];y=r['label']
        if not isinstance(x,list) or len(x)!=widths[0] or type(y) is not int or not 0<=y<widths[-1]:
            raise ValueError('invalid feature shape or class')
        x=[finite(v) for v in x]
        if any(abs(v)>10 for v in x):raise ValueError('features must be in [-10,10]')
        x=[0. if v==0 else v for v in x]
        key=tuple(x)
        if key in seen:raise ValueError('duplicate or overlapping feature row')
        seen.add(key);out.append(dict(features=x,label=y))
    return out

def prepare_training(spec):
    if not isinstance(spec,dict) or set(spec)!={'widths','seed','shuffle_seed','epochs','batch_size','rate','train','validation'}:
        raise ValueError('invalid training specification')
    if len(canonical(spec).encode())>48000:raise ValueError('training request byte budget')
    w=_widths(spec['widths']);n=_count(w)
    seed,shuffle,epochs,batch=(spec[k] for k in ('seed','shuffle_seed','epochs','batch_size'))
    if type(seed) is not int or not 0<=seed<2**32 or type(shuffle) is not int or not 0<=shuffle<2**32:
        raise ValueError('invalid seed')
    if type(epochs) is not int or not 1<=epochs<=100 or type(batch) is not int or not 1<=batch<=16:
        raise ValueError('invalid training schedule')
    rate=finite(spec['rate'])
    if not .0001<=rate<=.1:raise ValueError('invalid learning rate')
    seen=set();train=_dataset(spec['train'],w,64,seen);val=_dataset(spec['validation'],w,32,seen)
    if len(set(r['label'] for r in train))<2:raise ValueError('training requires at least two classes')
    # Proxy budget, not FLOPs or measured memory.
    work=n*(epochs*len(train)+2*(len(train)+len(val)))
    if work>MAX_WORK:raise ValueError('local training work budget exceeded')
    spec=dict(widths=w,seed=seed,shuffle_seed=shuffle,epochs=epochs,batch_size=batch,rate=rate,train=train,validation=val)
    body=dict(schema=1,policy=POLICY,specification=spec)
    return dict(**body,training_sha256=_hash(body),parameters=n,work_units=work,
                maximum_optimizer_steps=epochs*math.ceil(len(train)/batch),
                training_data_sha256=_hash(train),validation_data_sha256=_hash(val),
                device='cpu',executed=False,remote_called=False)

def _metrics(model,data,admit):
    losses=[];correct=0
    for r in data:
        if admit is not None:admit()
        loss,_=model._graph(r['features'],r['label'])
        prob=model.predict(r['features'])
        losses.append(loss);correct+=max(range(len(prob)),key=prob.__getitem__)==r['label']
    return dict(cross_entropy=math.fsum(losses)/len(data),accuracy=correct/len(data),rows=len(data))

def train(spec,training_sha256,confirm,*,admit=None):
    if confirm is not True:raise ValueError('explicit training authorization required')
    p=prepare_training(spec)
    if p['training_sha256']!=training_sha256:raise ValueError('training specification changed')
    s=p['specification'];model=DenseNetwork(s['widths'],s['seed']);initial=model.parameters[:]
    opt=Adam(p['parameters'],rate=s['rate']);rng=random.Random(s['shuffle_seed'])
    order=list(range(len(s['train'])));history=[];before=None;after=None;paused=False
    try:
        before=dict(train=_metrics(model,s['train'],admit),validation=_metrics(model,s['validation'],admit))
        for epoch in range(1,s['epochs']+1):
            rng.shuffle(order);losses=[]
            for offset in range(0,len(order),s['batch_size']):
                if admit is not None:admit()
                ids=order[offset:offset+s['batch_size']];g=[0.]*p['parameters']
                for i in ids:
                    r=s['train'][i];loss,grad=model._graph(r['features'],r['label'])
                    losses.append(loss)
                    g=[a+b for a,b in zip(g,grad)]
                model.parameters=opt.step(model.parameters,[x/len(ids) for x in g])
            history.append(dict(epoch=epoch,mean_pre_update_batch_loss=math.fsum(losses)/len(losses)))
        after=dict(train=_metrics(model,s['train'],admit),validation=_metrics(model,s['validation'],admit))
    except AdmissionPaused:paused=True
    artifact=None
    if opt.steps:
        artifact=dict(schema=1,policy=POLICY,widths=s['widths'],weights=model.parameters[:],
                      training_sha256=training_sha256,training_data_sha256=p['training_data_sha256'],
                      validation_data_sha256=p['validation_data_sha256'],optimizer_steps=opt.steps,
                      epochs_completed=len(history),training_complete=not paused,
                      weights_only=True,resumable_optimizer_state=False)
        artifact['sha256']=_hash(artifact)
        validate_artifact(artifact)
    result=dict(schema=1,policy=POLICY,training_sha256=training_sha256,
                parameter_count=p['parameters'],state='partial' if paused else 'completed',
                resource_paused=paused,optimizer_steps=opt.steps,epochs_completed=len(history),
                before=before,after=after,history=history,artifact=artifact,
                weights_changed=model.parameters!=initial,validation_used_for_gradient=False,
                data_provenance_verified=False,independent_validation=False,
                remote_called=False,large_model_training=False,
                limitation='Small CPU classifier, not a language model. Validation is disjoint by exact feature row only. Partial weights include completed batches. Weights-only artifact cannot resume Adam or certify accuracy.')
    result['sha256']=_hash(result)
    return result

def validate_artifact(a):
    if not isinstance(a,dict) or set(a)!={'schema','policy','widths','weights','training_sha256','training_data_sha256','validation_data_sha256','optimizer_steps','epochs_completed','training_complete','weights_only','resumable_optimizer_state','sha256'}:
        raise ValueError('invalid neural artifact')
    if len(canonical(a).encode())>MAX_ARTIFACT_BYTES:raise ValueError('artifact size')
    body=dict(a);key=body.pop('sha256')
    if _hash(body)!=key or type(a['schema']) is not int or a['schema']!=1 or a['policy']!=POLICY:
        raise ValueError('artifact identity mismatch')
    for k in ('training_sha256','training_data_sha256','validation_data_sha256'):_id(a[k])
    w=_widths(a['widths'])
    if not isinstance(a['weights'],list) or len(a['weights'])!=_count(w):raise ValueError('weight count')
    for v in a['weights']:finite(v)
    if type(a['optimizer_steps']) is not int or not 1<=a['optimizer_steps']<=6400 or type(a['epochs_completed']) is not int or not 0<=a['epochs_completed']<=100:
        raise ValueError('invalid training counters')
    if type(a['training_complete']) is not bool or a['weights_only'] is not True or a['resumable_optimizer_state'] is not False:
        raise ValueError('invalid artifact classification')
    return a

def _read(key,raw):
    _id(key)
    if not isinstance(raw,str) or len(raw.encode())>MAX_ARTIFACT_BYTES:raise ValueError('artifact storage budget')
    a=validate_artifact(json.loads(raw))
    if a['sha256']!=key or canonical(a)!=raw:raise ValueError('artifact storage identity mismatch')
    return a

def audit_neural(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='omega_neural_weights'").fetchone():return 0
    rows=db.execute('SELECT id,payload FROM omega_neural_weights LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('neural retention exceeded')
    for key,raw in rows:_read(key,raw)
    return len(rows)

class NeuralStore:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_neural_weights (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    def run(self,tuner,spec,training_sha256,confirm,*,admission_guard=None):
        if confirm is not True:raise ValueError('explicit training authorization required')
        check_admission(tuner.snapshot())
        guard=admission_guard if admission_guard is not None else lambda:check_admission(tuner.snapshot())
        r=train(spec,training_sha256,True,admit=guard)
        a=r['artifact']
        if a is None:return dict(report=r,saved=False,duplicate=False)
        raw=canonical(a);key=a['sha256']
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');count=audit_neural(db)
            old=db.execute('SELECT payload FROM omega_neural_weights WHERE id=?',(key,)).fetchone()
            if old is None:
                if count>=LIMIT:return dict(report=r,saved=False,duplicate=False)
                db.execute('INSERT INTO omega_neural_weights VALUES (?,?)',(key,raw))
            elif old[0]!=raw:raise ValueError('artifact identity conflict')
        return dict(report=r,saved=True,duplicate=old is not None)
    def get(self,key):
        _id(key)
        with closing(self.store.connect()) as db:
            r=db.execute('SELECT payload FROM omega_neural_weights WHERE id=?',(key,)).fetchone()
        if r is None:raise ValueError('neural artifact not found')
        return _read(key,r[0])
    def history(self):
        with closing(self.store.connect()) as db:
            db.execute('BEGIN')
            audit_neural(db)
            rows=db.execute('SELECT id,payload FROM omega_neural_weights ORDER BY id').fetchall()
        out=[]
        for key,raw in rows:
            a=_read(key,raw)
            out.append(dict(id=key,widths=a['widths'],parameters=len(a['weights']),
                            optimizer_steps=a['optimizer_steps'],training_complete=a['training_complete']))
        return dict(records=out,capacity=LIMIT)
    def predict(self,key,rows):
        a=self.get(key);m=DenseNetwork(a['widths']);m.parameters=a['weights'][:]
        if not isinstance(rows,list) or not 1<=len(rows)<=32:raise ValueError('prediction row count')
        probabilities=[m.predict(row) for row in rows]
        return dict(artifact_sha256=key,probabilities=probabilities,
                    classes=[max(range(len(p)),key=p.__getitem__) for p in probabilities],
                    calibrated=False,training_complete=a['training_complete'])
    def remove(self,key,confirm):
        _id(key)
        if confirm is not True:raise ValueError('explicit removal required')
        with closing(self.store.connect()) as db,db:
            if not db.execute('DELETE FROM omega_neural_weights WHERE id=?',(key,)).rowcount:raise ValueError('neural artifact not found')
        return dict(removed=key,backups_removed=False)

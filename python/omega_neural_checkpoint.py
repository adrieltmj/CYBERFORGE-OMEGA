"""Durable, batch-boundary Transformer training with sequential gradient accumulation."""
import json
import math
import sys
import secrets
from contextlib import closing
from omega_genesis import _hash,_id
from omega_workbench import canonical
from omega_cpu_policy import check_admission,AdmissionPaused
from omega_neural_transformer import prepare,Transformer,POLICY as TRANSFORMER_POLICY,_metrics
from prometheus_math import Adam,finite

POLICY='transformer_accumulation_checkpoint_v1'
LIMIT=8
MAX_BYTES=200000
MAX_SLICE=16

def runtime():
    return dict(implementation=sys.implementation.name,version=list(sys.version_info[:3]))

def preview(spec,accumulation):
    p=prepare(spec)
    if type(accumulation) is not int or not 1<=accumulation<=8:raise ValueError('accumulation must be 1–8')
    s=p['specification'];steps=math.ceil(len(s['train'])/accumulation)
    body=dict(schema=1,policy=POLICY,spec=s,accumulation=accumulation,runtime=runtime())
    return dict(**body,training_sha256=_hash(body),parameters=p['parameters'],work_units=p['work_units'],
                total_steps=steps*s['epochs'],steps_per_epoch=steps,
                graphs_live_per_example=1,executed=False,peak_memory_measured=False)

def _order(p,epoch):
    return sorted(range(len(p['spec']['train'])),key=lambda i:(_hash([p['spec']['seed'],epoch,i]),i))

def _seal(c):
    body=dict(c);body.pop('sha256',None);body['sha256']=_hash(body)
    if len(canonical(body).encode())>MAX_BYTES:raise ValueError('checkpoint byte budget')
    return body

def initial(p):
    m=Transformer(p['spec']['config'],p['spec']['seed'])
    return _seal(dict(schema=1,policy=POLICY,job_id=secrets.token_hex(32),
                      configuration={k:p[k] for k in ('schema','policy','spec','accumulation','runtime')},
                      training_sha256=p['training_sha256'],weights=m.weights,
                      adam_m=[0.]*p['parameters'],adam_v=[0.]*p['parameters'],
                      steps=0,epoch=0,batch=0))

def validate(c):
    if not isinstance(c,dict) or set(c)!={'schema','policy','job_id','configuration','training_sha256','weights','adam_m','adam_v','steps','epoch','batch','sha256'}:
        raise ValueError('invalid checkpoint schema')
    if len(canonical(c).encode())>MAX_BYTES or _seal(c)['sha256']!=c['sha256'] or type(c['schema']) is not int or c['schema']!=1 or c['policy']!=POLICY:
        raise ValueError('checkpoint integrity mismatch')
    _id(c['job_id']);_id(c['training_sha256'])
    cfg=c['configuration']
    if not isinstance(cfg,dict) or set(cfg)!={'schema','policy','spec','accumulation','runtime'}:
        raise ValueError('checkpoint configuration schema')
    p=preview(cfg['spec'],cfg['accumulation'])
    rt=cfg['runtime']
    if not isinstance(rt,dict) or set(rt)!={'implementation','version'} or not isinstance(rt['implementation'],str) or not 1<=len(rt['implementation'])<=64 or not isinstance(rt['version'],list) or len(rt['version'])!=3 or any(type(x) is not int or not 0<=x<=1000 for x in rt['version']):
        raise ValueError('checkpoint runtime metadata')
    expected={k:p[k] for k in cfg};expected['runtime']=rt
    if canonical(expected)!=canonical(cfg) or _hash(cfg)!=c['training_sha256']:raise ValueError('checkpoint specification mismatch')
    n=p['parameters']
    for k in ('weights','adam_m','adam_v'):
        a=c[k]
        if not isinstance(a,list) or len(a)!=n:raise ValueError('checkpoint tensor shape')
        for x in a:
            finite(x)
            if k=='adam_v' and x<0:raise ValueError('negative second moment')
    if any(type(c[k]) is not int for k in ('steps','epoch','batch')):raise ValueError('invalid checkpoint cursor')
    if not 0<=c['epoch']<=p['spec']['epochs'] or not 0<=c['batch']<p['steps_per_epoch'] or c['steps']!=c['epoch']*p['steps_per_epoch']+c['batch'] or c['steps']>p['total_steps']:
        raise ValueError('checkpoint cursor mismatch')
    if c['epoch']==p['spec']['epochs'] and c['batch']!=0:raise ValueError('invalid completed cursor')
    return p

def advance(c,max_steps,confirm,*,admit=None,commit=None,batch_gradients=None):
    if confirm is not True or type(max_steps) is not int or not 1<=max_steps<=MAX_SLICE:
        raise ValueError('explicit bounded training required')
    p=validate(c)
    if c['configuration']['runtime']!=runtime():raise ValueError('resume requires same Python runtime version')
    s=p['spec'];m=Transformer(s['config'],s['seed']);m.weights=c['weights'][:]
    opt=Adam(p['parameters'],rate=s['rate']);opt._m=c['adam_m'][:];opt._v=c['adam_v'][:];opt.steps=c['steps']
    current=c;paused=False;losses=[]
    for _ in range(min(max_steps,p['total_steps']-c['steps'])):
        epoch=current['epoch'];batch=current['batch'];order=_order(p,epoch)
        ids=order[batch*p['accumulation']:(batch+1)*p['accumulation']]
        g=[0.]*p['parameters'];batch_loss=[]
        try:
            def serial():
                for i in ids:
                    if admit:admit()
                    row=s['train'][i]
                    yield m.graph(row['tokens'],row['target'])
            computed=serial() if batch_gradients is None else batch_gradients(m,[s['train'][i] for i in ids])
            for loss,grad in computed:
                if len(grad)!=p['parameters'] or len(batch_loss)>=len(ids):
                    raise ValueError('gradient result shape mismatch')
                g=[finite(a+finite(b)) for a,b in zip(g,grad)];batch_loss.append(finite(loss))
            if len(batch_loss)!=len(ids):raise ValueError('incomplete gradient batch')
            if admit:admit()
        except AdmissionPaused:
            paused=True;break
        m.weights=opt.step(m.weights,[v/len(ids) for v in g])
        batch+=1
        if batch==p['steps_per_epoch']:epoch+=1;batch=0
        nxt=_seal(dict(current,weights=m.weights[:],adam_m=opt._m[:],adam_v=opt._v[:],
                       steps=opt.steps,epoch=epoch,batch=batch))
        if commit:commit(current,nxt)
        current=nxt;losses.append(math.fsum(batch_loss)/len(ids))
    return dict(checkpoint=current,steps_applied=current['steps']-c['steps'],
                batch_losses=losses,resource_paused=paused,
                complete=current['steps']==p['total_steps'])

def summary(c):
    p=validate(c)
    return dict(job_id=c['job_id'],sha256=c['sha256'],training_sha256=c['training_sha256'],
                config=p['spec']['config'],accumulation=p['accumulation'],steps=c['steps'],
                total_steps=p['total_steps'],epoch=c['epoch'],batch=c['batch'],
                complete=c['steps']==p['total_steps'],runtime_compatible=c['configuration']['runtime']==runtime())

def _read(key,raw):
    _id(key)
    if not isinstance(raw,str) or len(raw.encode())>MAX_BYTES:raise ValueError('checkpoint storage budget')
    c=json.loads(raw);validate(c)
    if c['job_id']!=key or canonical(c)!=raw:raise ValueError('checkpoint storage identity')
    return c

def audit_checkpoints(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='omega_neural_checkpoint'").fetchone():return 0
    rows=db.execute('SELECT id,payload FROM omega_neural_checkpoint LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('checkpoint retention exceeded')
    for key,raw in rows:_read(key,raw)
    return len(rows)

class CheckpointStore:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_neural_checkpoint (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    def start(self,spec,accumulation,training_sha256,confirm):
        if confirm is not True:raise ValueError('explicit checkpoint creation required')
        p=preview(spec,accumulation)
        if p['training_sha256']!=training_sha256:raise ValueError('training configuration changed')
        c=initial(p)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            if audit_checkpoints(db)>=LIMIT:raise ValueError('checkpoint registry full')
            db.execute('INSERT INTO omega_neural_checkpoint VALUES (?,?)',(c['job_id'],canonical(c)))
        return summary(c)
    def get(self,key):
        _id(key)
        with closing(self.store.connect()) as db:
            row=db.execute('SELECT payload FROM omega_neural_checkpoint WHERE id=?',(key,)).fetchone()
        if row is None:raise ValueError('checkpoint not found')
        return _read(key,row[0])
    def run(self,tuner,key,expected_sha256,max_steps,confirm,*,admission_guard=None,batch_gradients=None):
        c=self.get(key)
        if c['sha256']!=expected_sha256:raise ValueError('stale checkpoint; reload')
        def commit(old,new):
            with closing(self.store.connect()) as db,db:
                db.execute('BEGIN IMMEDIATE')
                if db.execute('UPDATE omega_neural_checkpoint SET payload=? WHERE id=? AND payload=?',
                              (canonical(new),key,canonical(old))).rowcount!=1:
                    raise ValueError('checkpoint changed concurrently')
        guard=admission_guard if admission_guard is not None else lambda:check_admission(tuner.snapshot())
        guard()
        r=advance(c,max_steps,confirm,admit=guard,commit=commit,batch_gradients=batch_gradients)
        return dict(report=summary(r['checkpoint']),steps_applied=r['steps_applied'],
                    batch_losses=r['batch_losses'],resource_paused=r['resource_paused'],
                    durable=True,remote_called=False)
    def history(self):
        with closing(self.store.connect()) as db:
            db.execute('BEGIN');audit_checkpoints(db)
            rows=db.execute('SELECT id,payload FROM omega_neural_checkpoint ORDER BY id').fetchall()
        return dict(records=[summary(_read(key,raw)) for key,raw in rows],capacity=LIMIT)
    def export(self,key,confirm):
        if confirm is not True:raise ValueError('explicit weights export required')
        c=self.get(key);p=validate(c)
        if not c['steps']:raise ValueError('no trained weights')
        a=dict(schema=1,policy=TRANSFORMER_POLICY,config=p['spec']['config'],weights=c['weights'],
               training_sha256=c['training_sha256'],optimizer_steps=c['steps'],
               epochs_completed=c['epoch'],training_complete=c['steps']==p['total_steps'])
        a['sha256']=_hash(a)
        return dict(artifact=a,checkpoint_sha256=c['sha256'],optimizer_state_in_export=False)
    def evaluate(self,tuner,key,confirm):
        if confirm is not True:raise ValueError('explicit evaluation required')
        c=self.get(key);p=validate(c);s=p['spec'];m=Transformer(s['config'],s['seed']);m.weights=c['weights'][:]
        r={k:_metrics(m,s[k],lambda:check_admission(tuner.snapshot())) for k in ('train','validation')}
        return dict(checkpoint_sha256=c['sha256'],metrics=r,weights_updated=False,independent_validation=False)
    def remove(self,key,expected_sha256,confirm):
        if confirm is not True:raise ValueError('explicit removal required')
        c=self.get(key)
        if c['sha256']!=expected_sha256:raise ValueError('stale checkpoint')
        with closing(self.store.connect()) as db,db:
            if db.execute('DELETE FROM omega_neural_checkpoint WHERE id=? AND payload=?',(key,canonical(c))).rowcount!=1:
                raise ValueError('checkpoint changed concurrently')
        return dict(removed=key,backups_removed=False)

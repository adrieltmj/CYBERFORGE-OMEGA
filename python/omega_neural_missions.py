"""Explicit, one-use neural missions over existing bounded PROMETHEUS engines."""
import json
import secrets
import time
from collections import OrderedDict
from threading import RLock
from omega_genesis import _hash,_id
from omega_workbench import canonical
from omega_cpu_policy import check_admission,AdmissionPaused
from omega_neural_dataset import training_spec
from omega_neural_hardware import preview_adaptive,run_adaptive
from omega_neural_language import prepare_language,train_language
from omega_neural_distributed import preview as distributed_preview,run as distributed_run
from omega_neural_external import preview as external_preview,run as external_run

POLICY='prometheus_neural_mission_v1'
TTL=300
LIMIT=8
ROUTES={
    'train_corpus':{'dataset_id','settings'},
    'resume':{'checkpoint_id','workers','max_steps'},
    'improve':{'track_id','dataset_id','settings'},
    'predict':{'source','key','rows'},
    'external':{'name','prompt','context','max_tokens','inspect_runtime'}
}

def plan(server,request):
    if not isinstance(request,dict) or set(request)!={'goal','options'} or len(canonical(request).encode())>48000:
        raise ValueError('invalid neural mission')
    goal=request['goal'];o=request['options']
    if not isinstance(goal,str) or goal not in ROUTES or not isinstance(o,dict) or set(o)!=ROUTES[goal]:
        raise ValueError('unknown neural mission or option schema')
    state=server.autotune.snapshot()
    admissible=True
    if goal=='train_corpus':
        d=server.datasets.get(_id(o['dataset_id']))
        if d['specification']['kind']=='numeric':
            p=training_spec(d,o['settings'])['training']
            a=preview_adaptive(p['specification'],state,target_parameters=p['parameters'],weight_bits=32)
            proposal=a['proposal'];route='adaptive_dense'
            admissible=proposal is not None
            binding=dict(dataset_id=d['id'],training=proposal,changes=a['changes'])
        else:
            route='corpus_transformer'
            p=prepare_language(d,o['settings'])
            binding=dict(dataset_id=d['id'],language_sha256=p['language_sha256'],
                         parameters=p['training']['parameters'],work_units=p['training']['work_units'],
                         quality=p['quality'])
    elif goal=='resume':
        c=server.checkpoints.get(_id(o['checkpoint_id']))
        p=distributed_preview(c,state,o['workers'],o['max_steps'])
        route=p['backend'];admissible=p['admissible']
        binding={k:p[k] for k in ('job_id','checkpoint_sha256','workers','max_steps','execution_sha256','planned_steps')}
    elif goal=='improve':
        route='continual_dense'
        p=server.continual.preview(server.datasets,_id(o['track_id']),_id(o['dataset_id']),o['settings'])
        binding={k:p[k] for k in ('job_id','track_sha256','parent','datasets','improvement_sha256','replay_rows','new_rows','validation_rows','work_units')}
    elif goal=='predict':
        key=_id(o['key'])
        if o['source']=='weights':
            a=server.neural.get(key);w=a['widths'];identity=a['sha256'];route='dense_inference'
        elif o['source']=='lineage':
            a=server.continual.get(key);w=a['widths'];identity=a['sha256'];route='active_version_inference'
        else:raise ValueError('unknown inference source')
        rows=o['rows']
        if not isinstance(rows,list) or not 1<=len(rows)<=32:raise ValueError('prediction row count')
        # Validate each row independently: repeated prediction inputs are valid.
        from prometheus_deep import DenseNetwork
        m=DenseNetwork(w)
        for row in rows:m._row(row)
        binding=dict(key=key,source_sha256=identity,rows=len(rows))
    else:
        if o['inspect_runtime'] is not True:raise ValueError('explicit runtime inspection required')
        route='ollama_inference'
        p=external_preview(state,o['name'],o['prompt'],o['max_tokens'],o['context'],True)
        admissible=p['admission']['admitted']
        binding=dict(model=p['model'],execution_sha256=p['execution_sha256'],
                     context=p['context'],max_tokens=p['max_tokens'])
    try:check_admission(state)
    except AdmissionPaused:admissible=False
    body=dict(schema=1,policy=POLICY,goal=goal,route=route,request_sha256=_hash(request),binding=binding)
    return dict(**body,mission_sha256=_hash(body),admissible=admissible,executed=False,
                runtime_inspection=goal=='external',automatic_fallback=False,
                automatic_activation=False,remote_training=False)

class NeuralMissions:
    def __init__(self,clock=time.monotonic):
        self.clock=clock;self.pending=OrderedDict();self.lock=RLock()
    def _expire(self):
        now=self.clock()
        for key in list(self.pending):
            if self.pending[key][0]<=now:del self.pending[key]
    def prepare(self,server,request):
        p=plan(server,request)
        ticket=None
        if p['admissible']:
            ticket=secrets.token_hex(24)
            with self.lock:
                self._expire()
                while len(self.pending)>=LIMIT:self.pending.popitem(last=False)
                self.pending[ticket]=(self.clock()+TTL,canonical(request),p['mission_sha256'])
        return dict(**p,ticket=ticket,expires_in_seconds=TTL if ticket else 0)
    def consume(self,server,ticket,mission_sha256,confirm):
        if confirm is not True or not isinstance(ticket,str) or len(ticket)!=48:
            raise ValueError('explicit neural mission authorization required')
        with self.lock:
            self._expire();entry=self.pending.get(ticket)
            if entry is None or entry[2]!=mission_sha256:raise ValueError('expired or mismatched neural mission')
            del self.pending[ticket]
        request=json.loads(entry[1]);p=plan(server,request)
        if not p['admissible']:raise AdmissionPaused('neural mission no longer admitted')
        if p['mission_sha256']!=mission_sha256:raise ValueError('neural mission changed; prepare again')
        return request,p

def run(server,ticket,mission_sha256,confirm):
    request,p=server.neural_missions.consume(server,ticket,mission_sha256,confirm)
    o=request['options'];b=p['binding'];route=p['route'];t=server.autotune
    gate=lambda:check_admission(t.snapshot())
    gate()
    if route=='adaptive_dense':
        q=b['training']
        result=run_adaptive(server.neural,t,q['specification'],q['training_sha256'],True)
    elif route=='corpus_transformer':
        result=train_language(server.datasets.get(b['dataset_id']),o['settings'],b['language_sha256'],True,admit=gate)
    elif route in ('serial_cpu','local_spawn_processes'):
        result=distributed_run(server.checkpoints,t,b['job_id'],b['checkpoint_sha256'],b['workers'],b['max_steps'],b['execution_sha256'],True)
    elif route=='continual_dense':
        result=server.continual.run(server.datasets,t,b['job_id'],o['dataset_id'],o['settings'],b['improvement_sha256'],True)
    elif route=='dense_inference':
        result=server.neural.predict(b['key'],o['rows'])
    elif route=='active_version_inference':
        result=server.continual.predict(b['key'],o['rows'])
    elif route=='ollama_inference':
        # Operation lock is held by HTTP handler; never wait for the LOGOS lock.
        if not server.logos_lock.acquire(blocking=False):raise ValueError('language engine busy; prepare again')
        try:result=external_run(t,o['name'],o['prompt'],o['max_tokens'],o['context'],b['execution_sha256'],True)
        finally:server.logos_lock.release()
    else:raise ValueError('unsupported neural route')
    out=dict(schema=1,policy=POLICY,mission_sha256=mission_sha256,route=route,result=result,
             dispatched=True,automatic_fallback=False,automatic_activation=False,
             remote_training=False,mission_persisted=False,
             limitation='Dispatch does not imply successful completion, accuracy or scientific validity. Inspect the underlying engine result. No remote training, automatic model switch or hidden retry.')
    out['sha256']=_hash(out);return out

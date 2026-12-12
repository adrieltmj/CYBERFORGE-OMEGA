"""Single explicit, one-use entry point for existing TITAN local engines."""
import json
import secrets
import time
import math
from collections import OrderedDict
from threading import RLock
from omega_genesis import _hash
from omega_workbench import canonical
from omega_cpu_policy import check_admission,AdmissionPaused,HOST_RESERVE
from omega_titan_infinity import plan_compute,run as cpu_run
from omega_titan_parallel import preview as parallel_preview,run as parallel_run
from omega_titan_acceleration import preview as gpu_preview,run as gpu_run
from omega_titan_scalable import preview as scale_preview,chunk_size
from omega_titan_resources import preview as resource_preview,run as resource_run
from omega_titan_validation import preview as validation_preview,run as validation_run

POLICY='titan_industrial_dispatch_v1'
TTL=180
LIMIT=8
ACTIONS=('cpu_plan','matrix_blocks','acceleration','scalable_start','scalable_resume',
         'adaptive_benchmark','adaptive_run','resource_queue','validation')
CLI={
    'distributed':'python/omega_titan_cluster_cli.py',
    'disk_statistics':'python/omega_titan_memory_cli.py',
}

def inventory():
    return dict(policy=POLICY,local_actions=list(ACTIONS),operator_managed_cli=dict(CLI),
                remote_transport=False,automatic_fallback=False,automatic_background=False,
                approval_ttl_seconds=TTL,approval_capacity=LIMIT,
                full_application_certified=False)

def _normalize(request):
    if not isinstance(request,dict) or set(request)!={'action','spec'} or request['action'] not in ACTIONS or not isinstance(request['spec'],dict):
        raise ValueError('unknown industrial action or schema')
    raw=canonical(request)
    if len(raw.encode())>48000:raise ValueError('industrial input budget')
    return json.loads(raw)

def _guard(state):
    check_admission(state)
    free=state.get('hardware',{}).get('available_bytes')
    if type(free) is int and free<HOST_RESERVE:raise AdmissionPaused('host memory reserve')

def _plan(server,q):
    action,s=q['action'],q['spec'];state=server.autotune.snapshot()
    try:_guard(state)
    except AdmissionPaused:
        return dict(action=action,admissible=False,reasons=['host_resource_pressure'],executed=False)
    if action=='cpu_plan':
        p=plan_compute(server,s);binding=p['execution_sha256']
    elif action=='matrix_blocks':
        p=parallel_preview(s,state);binding=p['execution_sha256']
    elif action=='acceleration':
        p=gpu_preview(s,state);binding=p['execution_sha256']
    elif action=='scalable_start':
        p=scale_preview(s);binding=p['spec_sha256']
        p=dict(**p,admissible=len(server.titan_scalable.history()['records'])<8)
    elif action=='scalable_resume':
        if set(s)!={'key','expected_sha256','max_chunks','max_seconds'}:
            raise ValueError('invalid resume specification')
        if type(s['max_chunks']) is not int or not 1<=s['max_chunks']<=64 or type(s['max_seconds']) not in (int,float) or not math.isfinite(s['max_seconds']) or not 0<s['max_seconds']<=10:
            raise ValueError('invalid resume budget')
        rows=server.titan_scalable.history()['records']
        record=next((r for r in rows if r['id']==s['key']),None)
        if record is None or record['sha256']!=s['expected_sha256']:raise ValueError('stale or missing checkpoint')
        p=dict(record=record,admissible=not record['complete'] and record['runtime_compatible'],
               next_chunk_samples=chunk_size(state),executed=False)
        binding=_hash(p)
    elif action in ('adaptive_benchmark','adaptive_run'):
        p=server.titan_adaptive.prepare(s,state)
        # A run must bind the actual chosen recommendation, not just its candidate set.
        binding=_hash(dict(approval=p['approval_sha256'],recommendation=p['recommendation']))
        if action=='adaptive_run' and not p['measured_history']:p=dict(p,admissible=False)
    elif action=='resource_queue':
        p=resource_preview(server.tasks,s,state);binding=p['approval_sha256']
    else:
        p=validation_preview(s,state);binding=p['approval_sha256']
    body=dict(policy=POLICY,action=action,request_sha256=_hash(q),engine_binding=binding,
              admissible=p['admissible'],resource_profile=state.get('profile','unknown'))
    return dict(**body,approval_sha256=_hash(body),engine=p,executed=False,
                automatic_fallback=False,automatic_background=False)

class IndustrialDispatch:
    def __init__(self,clock=time.monotonic):
        self.clock=clock;self.lock=RLock();self.pending=OrderedDict()
    def _expire(self):
        now=self.clock()
        for k in list(self.pending):
            if self.pending[k][0]<=now:del self.pending[k]
    def prepare(self,server,request):
        q=_normalize(request);p=_plan(server,q);ticket=None
        if p['admissible']:
            with self.lock:
                self._expire()
                while len(self.pending)>=LIMIT:self.pending.popitem(last=False)
                ticket=secrets.token_hex(24)
                self.pending[ticket]=(self.clock()+TTL,canonical(q),p['approval_sha256'])
        return dict(**p,ticket=ticket,expires_in_seconds=TTL if ticket else 0)
    def run(self,server,ticket,approval_sha256,confirm):
        if confirm is not True or not isinstance(ticket,str) or len(ticket)!=48:
            raise ValueError('explicit industrial execution required')
        with self.lock:
            self._expire();entry=self.pending.get(ticket)
            if entry is None or entry[2]!=approval_sha256:raise ValueError('expired or invalid industrial ticket')
            del self.pending[ticket]
        q=json.loads(entry[1]);p=_plan(server,q)
        if not p['admissible']:raise AdmissionPaused('industrial operation no longer admitted')
        if p['approval_sha256']!=approval_sha256:raise ValueError('industrial plan changed; prepare again')
        a,s,e=q['action'],q['spec'],p['engine'];t=server.autotune
        if a=='cpu_plan':
            child=server.titan_approvals.prepare(server,s)
            if not child['admissible'] or child['execution_sha256']!=e['execution_sha256']:
                raise ValueError('CPU route changed')
            result=cpu_run(server,child['ticket'],child['execution_sha256'],True)
        elif a=='matrix_blocks':result=parallel_run(t,s,e['execution_sha256'],True)
        elif a=='acceleration':result=gpu_run(t,s,e['execution_sha256'],True)
        elif a=='scalable_start':result=server.titan_scalable.start(s,e['spec_sha256'],True)
        elif a=='scalable_resume':result=server.titan_scalable.run(t,confirm=True,**s)
        elif a=='adaptive_benchmark':result=server.titan_adaptive.benchmark(t,s,e['approval_sha256'],True)
        elif a=='adaptive_run':result=server.titan_adaptive.run(t,s,e['approval_sha256'],True)
        elif a=='resource_queue':result=resource_run(server.tasks,t,s,e['approval_sha256'],True,events=server.events)
        else:result=validation_run(t,s,e['approval_sha256'],True)
        # Do not imply completion or persistence: engine owns those semantics.
        # Return native report unchanged to avoid a second large canonical object.
        return dict(policy=POLICY,action=a,approval_sha256=approval_sha256,
                    dispatched=True,result=result,automatic_fallback=False,automatic_retry=False,
                    automatic_background=False,full_application_certified=False)

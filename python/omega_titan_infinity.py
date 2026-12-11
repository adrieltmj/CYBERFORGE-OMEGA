"""Unified local scientific dispatch with exact approval and explicit backend policy."""
import json
import secrets
import time
from collections import OrderedDict
from threading import RLock
from omega_genesis import _hash
from omega_workbench import canonical,validate_plan,run_plan
from omega_operations import OPERATIONS
from omega_resources import estimate_validated
from omega_atlas import analyze_plan
from omega_scheduler import preview_schedule,run_parallel_plan,ELASTIC_WORKERS
from omega_cpu_policy import check_admission,AdmissionPaused
from omega_titan import capabilities
from omega_oracle import audit_report

POLICY='titan_unified_cpu_v1'
TTL=300
LIMIT=8
CPU_OPERATIONS=frozenset(OPERATIONS)-{'gpu_matmul'}

def _normalize(request):
    if not isinstance(request,dict) or set(request)!={'plan','mode','workers'} or len(canonical(request).encode())>48000:
        raise ValueError('invalid unified compute request')
    mode=request['mode'];workers=request['workers']
    if mode not in ('auto','serial','parallel') or type(workers) is not int or not 1<=workers<=ELASTIC_WORKERS or (mode=='serial' and workers!=1):
        raise ValueError('invalid compute mode or worker budget')
    plan=validate_plan(request['plan'])
    for item in plan:
        op=item['operation'];p=item['parameters']
        if op not in CPU_OPERATIONS:raise ValueError('GPU operations require the dedicated explicit GPU path')
        # Never leave nested pools or automatic native fallback implicit.
        if op in ('matrix_product','matrix_product_parallel'):
            p.setdefault('backend','python')
            if p['backend'] not in ('python','rust'):raise ValueError('explicit Python or Rust backend required')
        if op in ('matrix_product_parallel','batch_statistics'):
            p.setdefault('workers',1)
            if type(p['workers']) is not int or p['workers']!=1:
                raise ValueError('nested worker pools disabled in unified CPU plan')
        if op=='matrix_product_parallel':
            p.setdefault('verification','full')
            if p['verification']!='full':raise ValueError('full matrix verification required')
    return dict(plan=validate_plan(plan),mode=mode,workers=workers)

def plan_compute(server,request):
    q=_normalize(request);plan=q['plan'];state=server.autotune.snapshot()
    graph=analyze_plan(plan);resources=estimate_validated(plan,server.plan_budget)
    if not resources['admissible']:raise ValueError('plan exceeds configured credits')
    available=state.get('hardware',{}).get('available_bytes')
    cap=min(ELASTIC_WORKERS,state['limits']['workers'])
    if type(available) is not int:cap=min(cap,1)
    reasons=[]
    try:check_admission(state)
    except AdmissionPaused:reasons.append('resource_pressure')
    if type(available) is int and available<512*1024**2 and 'resource_pressure' not in reasons:
        reasons.append('resource_pressure')
    native=any(b['operation'] in ('matrix_product','matrix_product_parallel') and b['parameters']['backend']=='rust' for b in plan)
    if native and not capabilities()['rust_executable_present']:reasons.append('native_backend_unavailable')
    batch_limit=state['limits'].get('batch_credit_limit',24)
    workers=min(q['workers'],max(1,cap))
    schedule=None;route='serial_cpu'
    if q['mode']!='serial' and workers>1:
        candidate=preview_schedule(plan,workers,server.plan_budget,worker_cap=ELASTIC_WORKERS,batch_credit_limit=batch_limit)
        if candidate['parallel_batches']:
            schedule=candidate;route='parallel_cpu'
    if q['mode']=='parallel' and (schedule is None or schedule['worker_limit']!=q['workers']):
        reasons.append('requested_parallelism_unavailable')
    body=dict(schema=1,policy=POLICY,request_sha256=_hash(q),plan_sha256=_hash(plan),
              route=route,workers=schedule['worker_limit'] if schedule else 1,
              schedule=schedule,credits=resources['credits'],credit_limit=server.plan_budget,
              native_requested=native,operation_count=graph['operation_count'])
    return dict(**body,execution_sha256=_hash(body),admissible=not reasons,reasons=reasons,
                worker_cap=cap,profile=state.get('profile','unknown'),
                graph=graph,normalization='matrix backend defaults to Python; nested worker count defaults to one; full verification',
                executed=False,gpu_activated=False,remote_called=False,
                automatic_retry=False,automatic_fallback=False,
                limitation='Bounded registered CPU operations; credits are not FLOPs, time or peak memory. Signature validation is not solver input validation. Rust availability is not a performance guarantee.')

class ComputeApprovals:
    def __init__(self,clock=time.monotonic):
        self.clock=clock;self.pending=OrderedDict();self.lock=RLock()
    def _expire(self):
        now=self.clock()
        for key in list(self.pending):
            if self.pending[key][0]<=now:del self.pending[key]
    def prepare(self,server,request):
        q=_normalize(request);p=plan_compute(server,q);ticket=None
        if p['admissible']:
            ticket=secrets.token_hex(24)
            with self.lock:
                self._expire()
                while len(self.pending)>=LIMIT:self.pending.popitem(last=False)
                self.pending[ticket]=(self.clock()+TTL,canonical(q),p['execution_sha256'])
        return dict(**p,ticket=ticket,expires_in_seconds=TTL if ticket else 0,normalized_plan=q['plan'])
    def consume(self,server,ticket,execution_sha256,confirm):
        if confirm is not True or not isinstance(ticket,str) or len(ticket)!=48:
            raise ValueError('explicit compute authorization required')
        with self.lock:
            self._expire();entry=self.pending.get(ticket)
            if entry is None or entry[2]!=execution_sha256:raise ValueError('expired or mismatched compute approval')
            del self.pending[ticket]
        q=json.loads(entry[1]);p=plan_compute(server,q)
        if not p['admissible']:raise AdmissionPaused('compute plan no longer admitted')
        if p['execution_sha256']!=execution_sha256:raise ValueError('compute route changed; prepare again')
        return q,p

def run(server,ticket,execution_sha256,confirm):
    q,p=server.titan_approvals.consume(server,ticket,execution_sha256,confirm)
    def guard(required_workers=1):
        state=server.autotune.snapshot()
        check_admission(state,required_workers)
        free=state.get('hardware',{}).get('available_bytes')
        if (type(free) is int and free<512*1024**2) or (required_workers>1 and type(free) is not int):
            raise AdmissionPaused('insufficient known compute memory')
    guard(p['workers'])
    if p['route']=='parallel_cpu':
        s=p['schedule']
        envelope=run_parallel_plan(q['plan'],s['workers_requested'],budget=server.plan_budget,
                 events=server.events,worker_cap=ELASTIC_WORKERS,batch_credit_limit=s['batch_credit_limit'],
                 admission_guard=guard,expected_schedule=s)
    else:
        envelope=run_plan(q['plan'],budget=server.plan_budget,events=server.events,admission_guard=guard)
    # Store the standard envelope first: audit failures must not erase it.
    server.store.save('plan',envelope)
    results=envelope['report']['results']
    audit=None;audit_status='completed'
    try:
        guard()
        a=audit_report(envelope)
        audit={k:a[k] for k in ('sha256','summary','all_operations_checked_and_pass')}
    except AdmissionPaused:audit_status='resource_paused'
    except (ValueError,TypeError,ArithmeticError,KeyError):audit_status='unavailable'
    items=[]
    for b,r in zip(q['plan'],results):
        actual=r.get('result',{}).get('backend') if isinstance(r.get('result'),dict) else None
        items.append(dict(id=b['id'],operation=b['operation'],status=r['status'],reported_backend=actual))
    out=dict(schema=1,policy=POLICY,execution_sha256=execution_sha256,route=p['route'],
             worker_limit=p['workers'],report_sha256=envelope['sha256'],report_saved=True,
             operations=items,all_operations_succeeded=all(r['status']=='ok' for r in results),
             audit_status=audit_status,audit=audit,automatic_retry=False,
             automatic_fallback=False,gpu_activated=False,remote_called=False,
             scientific_validity_proven=False,execution_envelope_persisted=False,
             limitation='Original report retained in standard plan history, subject to its retention policy. ORACLE checks selected claims only; unsupported operations are not independently verified.')
    out['sha256']=_hash(out);return out

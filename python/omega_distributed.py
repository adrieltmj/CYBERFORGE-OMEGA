"""Transport-neutral distributed compute for explicitly trusted offline workers.

No network listener, remote shell, arbitrary code, or automatic host discovery.
The coordinator keeps the original manifest and an out-of-band shared key.
"""
import hashlib
import hmac
import json
import secrets
from omega_operations import OPERATIONS,bind_parameters
from omega_resources import CREDITS,MAX_CREDITS,enforce_budget
from omega_workbench import VERSION,canonical,validate_plan
from omega_scheduler import _execute
from omega_oracle import audit_report

# Restrict the first distributed protocol to independently checkable CPU kernels.
ALLOWED=frozenset({'describe','dot','polynomial','linear_system','rational_linear_system',
                   'rational_interpolate','signal_convolve'})
MAX_WORKERS=8
MAX_SHARD_CREDITS=32
PROTOCOL='omega_offline_compute_v1'


def _key(key):
    if not isinstance(key,bytes) or len(key)!=32: raise ValueError('expected 32-byte shared key')
    return key


def _digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def _sign(body,key):
    raw=canonical(body).encode()
    envelope=dict(body=body,mac=hmac.new(_key(key),raw,hashlib.sha256).hexdigest())
    canonical(envelope)
    return envelope


def _open(envelope,key):
    if not isinstance(envelope,dict) or set(envelope)!={'body','mac'} or not isinstance(envelope['mac'],str):
        raise ValueError('invalid signed envelope')
    expected=_sign(envelope['body'],key)['mac']
    if not hmac.compare_digest(expected,envelope['mac']): raise ValueError('authentication failed')
    if not isinstance(envelope['body'],dict): raise ValueError('invalid envelope body')
    return envelope['body']


def _independent(plan,budget=MAX_CREDITS):
    plan=validate_plan(plan);enforce_budget(plan,budget)
    for b in plan:
        if b['operation'] not in ALLOWED or any(isinstance(v,dict) and '$ref' in v for v in b['parameters'].values()):
            raise ValueError('only independently checkable, dependency-free CPU operations allowed')
        bind_parameters(b['operation'],b['parameters'])
    return plan


def _layout(plan,workers):
    groups=[[] for _ in range(workers)];loads=[0]*workers
    for i,b in sorted(enumerate(plan),key=lambda t:(-CREDITS[t[1]['operation']],t[0])):
        dest=min(range(workers),key=lambda j:(loads[j],j));cost=CREDITS[b['operation']]
        if loads[dest]+cost>MAX_SHARD_CREDITS: raise ValueError('shard credit budget exceeded')
        groups[dest].append((i,b));loads[dest]+=cost
    return [[b for _,b in sorted(g)] for g in groups if g]


def split_plan(plan,workers,key,*,budget=MAX_CREDITS):
    """Prepare signed shards, never execute them."""
    _key(key);plan=_independent(plan,budget)
    if type(workers) is not int or not 1<=workers<=MAX_WORKERS: raise ValueError('invalid worker count')
    groups=_layout(plan,min(workers,len(plan)))
    run_id=secrets.token_hex(16)
    tasks=[dict(protocol=PROTOCOL,kind='task',run_id=run_id,shard=i,plan=group,version=VERSION)
           for i,group in enumerate(groups)]
    manifest=dict(protocol=PROTOCOL,kind='manifest',run_id=run_id,version=VERSION,
                  plan=plan,workers=workers,budget=budget,task_digests=[_digest(t) for t in tasks])
    return _sign(manifest,key),[_sign(t,key) for t in tasks]


def _report(plan,records):
    body=dict(version=VERSION,plan=plan,results=records)
    return dict(report=body,sha256=_digest(body))


def run_shard(task,key,*,admission_guard=None):
    body=_open(task,key)
    if set(body)!={'protocol','kind','run_id','shard','plan','version'} or body['protocol']!=PROTOCOL or body['kind']!='task' or body['version']!=VERSION:
        raise ValueError('incompatible task')
    if type(body['shard']) is not int or not 0<=body['shard']<MAX_WORKERS:
        raise ValueError('invalid shard')
    if not isinstance(body['run_id'],str) or len(body['run_id'])!=32 or any(c not in '0123456789abcdef' for c in body['run_id']):
        raise ValueError('invalid run identifier')
    plan=_independent(body['plan'],MAX_SHARD_CREDITS)
    records=[]
    for b in plan:
        if admission_guard is not None: admission_guard(1)
        record=_execute(b['operation'],b['parameters'])
        records.append(dict(id=b['id'],module=OPERATIONS[b['operation']][0],**record))
    return _sign(dict(protocol=PROTOCOL,kind='result',version=VERSION,run_id=body['run_id'],
                      shard=body['shard'],task_digest=_digest(body),report=_report(plan,records)),key)


def _collect(manifest,responses,key,require_complete):
    """Validate received shards without accepting a partial scientific report."""
    m=_open(manifest,key)
    if set(m)!={'protocol','kind','run_id','version','plan','workers','budget','task_digests'} or m['kind']!='manifest' or m['protocol']!=PROTOCOL or m['version']!=VERSION:
        raise ValueError('incompatible manifest')
    plan=_independent(m['plan'],m['budget'])
    workers=m['workers']
    if type(workers) is not int or not 1<=workers<=MAX_WORKERS: raise ValueError('invalid worker count')
    groups=_layout(plan,min(workers,len(plan)))
    if not isinstance(m['task_digests'],list) or len(m['task_digests'])!=len(groups) or not isinstance(responses,list) or len(responses)>len(groups) or (require_complete and len(responses)!=len(groups)):
        raise ValueError('missing or extra shards')
    for i,group in enumerate(groups):
        task=dict(protocol=PROTOCOL,kind='task',run_id=m['run_id'],shard=i,plan=group,version=VERSION)
        if _digest(task)!=m['task_digests'][i]:
            raise ValueError('manifest task binding mismatch')
    records={};seen=set()
    for response in responses:
        b=_open(response,key)
        if set(b)!={'protocol','kind','version','run_id','shard','task_digest','report'} or b['protocol']!=PROTOCOL or b['kind']!='result' or b['version']!=VERSION or b['run_id']!=m['run_id']:
            raise ValueError('incompatible result')
        i=b['shard']
        if type(i) is not int or not 0<=i<len(groups) or i in seen: raise ValueError('duplicate or invalid shard')
        task=dict(protocol=PROTOCOL,kind='task',run_id=m['run_id'],shard=i,plan=groups[i],version=VERSION)
        if b['task_digest']!=m['task_digests'][i] or b['task_digest']!=_digest(task):
            raise ValueError('task binding mismatch')
        envelope=b['report']
        if not isinstance(envelope,dict) or not isinstance(envelope.get('report'),dict) or envelope['report'].get('plan')!=groups[i] or envelope['report'].get('version')!=VERSION:
            raise ValueError('unexpected result plan')
        audit=audit_report(envelope)
        if not audit['all_operations_checked_and_pass']: raise ValueError('independent verification failed')
        for r in envelope['report']['results']: records[r['id']]=r
        seen.add(i)
    return m,plan,groups,records,seen


def shard_progress(manifest,responses,key):
    m,plan,groups,records,seen=_collect(manifest,responses,key,False)
    return dict(run_id=m['run_id'],total_shards=len(groups),verified_shards=sorted(seen),
                missing_shards=[i for i in range(len(groups)) if i not in seen],
                verified_operations=len(records),total_operations=len(plan),
                complete=len(seen)==len(groups),assembled=False)


def assemble(manifest,responses,key):
    """Reject missing/duplicate/stale shards and independently audit all results."""
    m,plan,groups,records,seen=_collect(manifest,responses,key,True)
    report=_report(plan,[records[b['id']] for b in plan])
    return dict(report=report,distribution=dict(protocol=PROTOCOL,run_id=m['run_id'],shards=len(groups),
                 verification='independent_supported_claims',task_digests=m['task_digests']))

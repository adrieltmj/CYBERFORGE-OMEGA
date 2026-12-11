"""Deterministic, side-effect-free scheduling of bounded scientific jobs."""
import hashlib
import re
from omega_atlas_contract import atlas_job_manifest, _integer, MAX_WORKERS

MAX_JOBS = 8
MAX_QUEUE_BYTES = 32768


def atlas_schedule_round(jobs, workers, busy_worker_ids=None, aging_interval=10):
    """Recommend one job per available declared worker for a single round.

    Effective priority = min(2, priority + waiting_ticks // aging_interval).
    Ties favor longer waits, then job ID. Ordered augmenting-path matching
    preserves the admission of earlier ranked jobs while allowing them to
    switch eligible workers, avoiding avoidable allocation conflicts.
    No clock, worker discovery, execution, reservation or network activity.
    """
    from omega_workbench import canonical

    interval = _integer(aging_interval,1,1000)
    if not isinstance(jobs,list) or not 1<=len(jobs)<=MAX_JOBS:
        raise ValueError('invalid scheduling queue size')
    if not isinstance(workers,list) or len(workers)>MAX_WORKERS:
        raise ValueError('invalid scheduling worker count')
    if len(canonical({'jobs':jobs,'workers':workers}).encode('utf-8'))>MAX_QUEUE_BYTES:
        raise ValueError('scheduling input byte budget exceeded')
    if busy_worker_ids is None:
        busy_worker_ids = []
    if (not isinstance(busy_worker_ids,list) or len(busy_worker_ids)>MAX_WORKERS
            or any(not isinstance(w,str) for w in busy_worker_ids)
            or len(set(busy_worker_ids))!=len(busy_worker_ids)):
        raise ValueError('invalid busy worker list')
    busy = set(busy_worker_ids)
    prepared = {}
    worker_ids = None
    for job in jobs:
        if not isinstance(job,dict) or set(job)!={'id','priority','waiting_ticks','plan'}:
            raise ValueError('invalid scheduling job schema')
        key = job['id']
        if (not isinstance(key,str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}',key)
                or key in prepared):
            raise ValueError('invalid or duplicate scheduling job ID')
        priority = _integer(job['priority'],0,2)
        waiting = _integer(job['waiting_ticks'],0,1000000)
        admission = atlas_job_manifest(job['plan'],workers)
        ids = {w['id'] for w in admission['workers']}
        if worker_ids is None:
            worker_ids = ids
            if not busy<=ids:
                raise ValueError('unknown busy worker ID')
        eligible = sorted(admission['eligible_worker_ids'])
        manifest = admission['manifest']
        prepared[key] = {'id':key,'priority':priority,'waiting_ticks':waiting,
                         'effective_priority':min(2,priority+waiting//interval),
                         'manifest_sha256':manifest['sha256'],'plan_sha256':manifest['plan_sha256'],
                         'credits':manifest['credits'],'eligible_workers':eligible,
                         'available_workers':[w for w in eligible if w not in busy]}
    order = sorted(prepared,key=lambda k:(-prepared[k]['effective_priority'],
                                         -prepared[k]['waiting_ticks'],k))
    owner = {}

    def augment(key,visited):
        for worker in prepared[key]['available_workers']:
            if worker in visited:
                continue
            visited.add(worker)
            if worker not in owner or augment(owner[worker],visited):
                owner[worker] = key
                return True
        return False

    for key in order:
        augment(key,set())
    assigned = {job:worker for worker,job in owner.items()}
    results = []
    for key in order:
        row = prepared[key]
        chosen = assigned.get(key)
        reason = (None if chosen is not None else
                  'no_eligible_worker' if not row['eligible_workers'] else
                  'all_eligible_workers_busy' if not row['available_workers'] else
                  'capacity_allocated_to_other_jobs')
        results.append(dict(row,worker_id=chosen,status='recommended' if chosen else 'deferred',
                            reason=reason))
    body = {'schema':1,'policy':'priority_aging_bipartite_round_v1',
            'aging_interval':interval,'busy_worker_ids':sorted(busy),
            'idle_worker_ids':sorted(worker_ids-busy-set(owner)),
            'job_order':order,'jobs':results,'recommended_count':len(assigned),
            'deferred_count':len(jobs)-len(assigned)}
    return dict(body,schedule_sha256=hashlib.sha256(canonical(body).encode('utf-8')).hexdigest(),
                worker_declarations_verified=False,hardware_verified=False,
                execution_performed=False,reservations_performed=False,persisted=False,
                starvation_freedom_certified=False)

"""Deterministic, bounded performance simulation for scientific DAGs."""
import hashlib
from omega_atlas_contract import _integer
from omega_atlas_dag import atlas_dag_plan

MAX_DURATION = 1_000_000
MAX_SLOTS = 8


def _simulate(order,parents,durations,slots,transfer,policy,ranks):
    pending = set(order)
    placed = {}
    available = [0]*slots
    position = {k:i for i,k in enumerate(order)}
    while pending:
        ready = [k for k in pending if all(p in placed for p in parents[k])]
        if not ready:
            raise ValueError('no schedulable DAG stage')
        key = min(ready,key=lambda k: (position[k],) if policy=='topological'
                  else (-ranks[k],position[k]))
        def placement(slot):
            earliest = max([available[slot]]+[
                placed[p]['finish_ticks']+(transfer if placed[p]['slot']!=slot else 0)
                for p in parents[key]])
            return earliest+durations[key],earliest,slot
        end,start,slot = min(placement(s) for s in range(slots))
        placed[key] = {'id':key,'slot':slot,'start_ticks':start,'finish_ticks':end,
                       'duration_ticks':durations[key]}
        available[slot] = end
        pending.remove(key)
    schedule = [placed[k] for k in order]
    makespan = max(available)
    work = sum(durations.values())
    # Independently check dependencies and non-overlap before reporting.
    for row in schedule:
        k = row['id']
        for p in parents[k]:
            parent = placed[p]
            delay = transfer if parent['slot']!=row['slot'] else 0
            if row['start_ticks']<parent['finish_ticks']+delay:
                raise ValueError('invalid simulated dependency placement')
    slot_work = []
    for slot in range(slots):
        events = sorted((r for r in schedule if r['slot']==slot),key=lambda r:r['start_ticks'])
        if any(a['finish_ticks']>b['start_ticks'] for a,b in zip(events,events[1:])):
            raise ValueError('overlapping simulated stages')
        slot_work.append(sum(r['duration_ticks'] for r in events))
    crossings = sum(placed[p]['slot']!=placed[k]['slot'] for k in order for p in parents[k])
    return {'policy':policy,'slot_count':slots,'makespan_ticks':makespan,'schedule':schedule,
            'slot_busy_ticks':slot_work,'idle_slot_ticks':slots*makespan-work,
            'utilization':work/(slots*makespan),'cross_slot_edges':crossings,
            'total_edge_delay_ticks':crossings*transfer,'schedule_constraints_checked':True}


def atlas_performance_compare(nodes,durations_ticks,slots=2,transfer_ticks=0):
    """Compare two list scheduling heuristics on identical abstract compute slots.

    Duration and per-cross-slot dependency delay are supplied integer ticks.
    Slots are homogeneous, always available, nonpreemptive; independent
    transfers overlap and consume no modeled worker/link capacity. Each
    stage occupies one slot. This is a schedule simulation, not a benchmark
    or resource reservation; no solver execution or network activity.
    """
    from omega_workbench import canonical

    slots = _integer(slots,1,MAX_SLOTS)
    transfer = _integer(transfer_ticks,0,MAX_DURATION)
    graph = atlas_dag_plan(nodes)
    order = graph['topological_order']
    if not isinstance(durations_ticks,dict) or set(durations_ticks)!=set(order):
        raise ValueError('duration required for each DAG stage')
    durations = {k:_integer(durations_ticks[k],1,MAX_DURATION) for k in order}
    parents = {n['id']:n['dependencies'] for n in graph['nodes']}
    children = {n['id']:n['successors'] for n in graph['nodes']}
    ranks = {}
    for k in reversed(order):
        ranks[k] = durations[k]+max((ranks[c] for c in children[k]),default=0)
    work = sum(durations.values())
    critical = max(ranks.values())
    lower = max(critical,(work+slots-1)//slots)
    candidates = [_simulate(order,parents,durations,slots,transfer,p,ranks)
                  for p in ('topological','critical_first')]
    for candidate in candidates:
        elapsed = candidate['makespan_ticks']
        if elapsed<lower:
            raise ValueError('simulated schedule violates lower bound')
        candidate.update(speedup_vs_serial=work/elapsed,
                         gap_above_lower_bound_ticks=elapsed-lower,
                         lower_bound_attained=elapsed==lower)
    best = min(candidates,key=lambda r:(r['makespan_ticks'],r['cross_slot_edges'],r['policy']))
    # A sequential schedule is always possible using one of the slots.
    # Report when both heuristics would underperform that simple baseline.
    serial = _simulate(order,parents,durations,1,transfer,'topological',ranks)
    body = {'schema':1,'policy':'homogeneous_dag_schedule_comparison_v1',
            'graph_sha256':graph['graph_sha256'],'durations_ticks':durations,
            'slot_count':slots,'transfer_ticks':transfer,'serial_work_ticks':work,
            'critical_path_ticks_without_transfers':critical,'lower_bound_ticks':lower,
            'serial_baseline':serial,'candidates':candidates,
            'recommended_policy':'serial_baseline' if work<best['makespan_ticks'] else best['policy'],
            'recommended_makespan_ticks':min(work,best['makespan_ticks']),
            'modeled_optimum_certified':min(work,best['makespan_ticks'])==lower}
    return dict(body,comparison_sha256=hashlib.sha256(canonical(body).encode()).hexdigest(),
                measured_performance=False,hardware_verified=False,
                execution_performed=False,network_performed=False,
                real_speedup_certified=False,persisted=False)

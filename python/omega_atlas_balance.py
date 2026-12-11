"""Bounded scientific allocation preview using declared residual credits."""
import hashlib
from fractions import Fraction
from omega_atlas_scheduler import atlas_schedule_round
from omega_atlas_contract import _integer


def atlas_balance_round(jobs,workers,used_credits,unavailable_worker_ids=None,aging_interval=10):
    """Rank scientific jobs and recommend at most one new job per worker.

    Preserve lexicographic priority admission. Among equally admitted jobs,
    minimize the sum of squared projected credit utilization fractions.
    Credits are declared admission units, not actual CPU/GPU utilization.
    A bitmask dynamic program uses at most 256 worker subsets per step.
    No reservations, execution, remote activity or state mutation.
    """
    from omega_workbench import canonical

    preview = atlas_schedule_round(jobs,workers,unavailable_worker_ids,aging_interval)
    limits = {w['id']:w['credit_limit'] for w in workers}
    if not isinstance(used_credits,dict) or set(used_credits)!=set(limits):
        raise ValueError('used credits required for each declared worker')
    used = {k:_integer(v,0,limits[k]) for k,v in used_credits.items()}
    names = sorted(limits)
    index = {name:i for i,name in enumerate(names)}
    blocked = set(preview['busy_worker_ids'])
    rows = preview['jobs']
    options = []
    for row in rows:
        options.append([w for w in row['available_workers']
                        if used[w]+row['credits']<=limits[w]])

    # Per subset, retain the best priority admission bits, additive
    # utilization cost and deterministic lexicographic worker assignment.
    # Future feasibility and incremental costs depend only on the subset.
    dp = {0:(0,Fraction(0),())}
    sentinel = len(names)

    def retain(target,mask,candidate):
        old = target.get(mask)
        if old is None or (-candidate[0],candidate[1],candidate[2])<(-old[0],old[1],old[2]):
            target[mask] = candidate

    for row,eligible in zip(rows,options):
        nxt = {}
        for mask,(bits,cost,chosen) in dp.items():
            retain(nxt,mask,(bits<<1,cost,chosen+(sentinel,)))
            for name in eligible:
                i = index[name]
                bit = 1<<i
                if mask&bit:
                    continue
                before = Fraction(used[name],limits[name])
                after = Fraction(used[name]+row['credits'],limits[name])
                retain(nxt,mask|bit,((bits<<1)|1,cost+after*after-before*before,chosen+(i,)))
        dp = nxt
    _,increment,assignment = min(dp.values(),key=lambda x:(-x[0],x[1],x[2]))
    projected = dict(used)
    results = []
    for row,eligible,i in zip(rows,options,assignment):
        selected = names[i] if i!=sentinel else None
        if selected is not None:
            projected[selected] += row['credits']
        reason = (None if selected is not None else
                  'no_eligible_worker' if not row['eligible_workers'] else
                  'all_eligible_workers_unavailable' if not row['available_workers'] else
                  'insufficient_residual_credits' if not eligible else
                  'capacity_allocated_to_other_jobs')
        results.append(dict(row,available_workers=row['available_workers'],
                            residual_eligible_workers=eligible,worker_id=selected,
                            status='recommended' if selected is not None else 'deferred',reason=reason))
    loads = [{'id':w,'credit_limit':limits[w],'used_credits':used[w],
              'projected_credits':projected[w],'remaining_credits':limits[w]-projected[w],
              'projected_utilization':projected[w]/limits[w],
              'unavailable':w in blocked} for w in names]
    objective = sum((Fraction(used[w],limits[w])**2 for w in names),Fraction(0))+increment
    count = sum(r['worker_id'] is not None for r in results)
    body = {'schema':1,'policy':'priority_residual_credit_balance_v1',
            'aging_interval':aging_interval,'jobs':results,'workers':loads,
            'recommended_count':count,'deferred_count':len(rows)-count,
            'projected_squared_utilization_sum':float(objective)}
    digest = hashlib.sha256(canonical(body).encode('utf-8')).hexdigest()
    return dict(body,schedule_sha256=digest,worker_declarations_verified=False,
                actual_utilization_verified=False,reservations_performed=False,
                execution_performed=False,persisted=False)


def balance_registered(registry,jobs,used_credits,aging_interval=10):
    """Take a registry snapshot for local planning; no durable assignment."""
    records = registry.list()
    result = atlas_balance_round(jobs,[r['declaration'] for r in records],used_credits,
                                 [r['declaration']['id'] for r in records if r['availability']!='ready'],
                                 aging_interval)
    return dict(result,registry_snapshot=[{'id':r['declaration']['id'],'sha256':r['sha256'],
                                          'availability':r['availability']} for r in records],
                registry_integrity_checked=True)

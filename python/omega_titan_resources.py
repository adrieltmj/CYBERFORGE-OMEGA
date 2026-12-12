"""Explicit energy-aware serial queue slices with cooperative resource budgets."""
import math
import time
from omega_cpu_policy import check_admission,AdmissionPaused,HOST_RESERVE
from omega_distributed import ALLOWED
from omega_genesis import _hash
from omega_persistent_tasks import QueueChanged
from omega_resources import PlanBudgetError

POLICY='titan_energy_queue_v1'

def _number(x,lo,hi):
    return type(x) in (int,float) and math.isfinite(x) and lo<=x<=hi

def normalize(spec):
    if not isinstance(spec,dict) or set(spec)!={'max_tasks','max_seconds','cpu_seconds','min_battery','max_temperature','max_credits'}:
        raise ValueError('invalid resource request')
    for k,lo,hi in [('max_tasks',1,8),('max_credits',1,128)]:
        if type(spec[k]) is not int or not lo<=spec[k]<=hi:raise ValueError('invalid resource limit')
    for k,lo,hi in [('max_seconds',1,60),('cpu_seconds',.1,30),('min_battery',15,80),('max_temperature',65,80)]:
        if not _number(spec[k],lo,hi):raise ValueError('invalid resource threshold')
    return dict(spec)

def policy(spec,state):
    sensors=state.get('sensors',{});hardware=state.get('hardware',{});thermal=state.get('thermal',{})
    source=sensors.get('power_source','unknown')
    battery=sensors.get('battery_percent');temp=sensors.get('cpu_soc_temperature_c')
    known_battery=_number(battery,0,100);known_temp=_number(temp,-20,150)
    free=hardware.get('available_bytes')
    known_memory=type(free) is int and free>=0
    profile=state.get('profile','eco')
    caps={'eco':(1,2,8),'balanced':(2,5,24),'performance':(4,15,64),'workstation':(8,30,128)}
    tasks,cpu,credits=caps.get(profile,caps['eco'])
    if source!='external':tasks=min(tasks,2);cpu=min(cpu,5);credits=min(credits,24)
    if not known_temp or not known_memory or (source!='external' and not known_battery):
        tasks=min(tasks,1);cpu=min(cpu,2);credits=min(credits,8)
    energy=state.get('energy',{})
    tasks=min(tasks,energy.get('batch_plan_limit',tasks))
    credits=min(credits,state.get('limits',{}).get('batch_credit_limit',credits))
    reason=None
    try:check_admission(state)
    except AdmissionPaused:reason='resource_pressure'
    if known_memory and free<HOST_RESERVE:reason='memory_reserve'
    if known_battery and source!='external' and battery<=spec['min_battery']:reason='battery_reserve'
    if known_temp and temp>=spec['max_temperature']:reason='temperature_limit'
    forecast=thermal.get('projected_20s_c');trend=thermal.get('trend_c_per_min')
    if known_temp and _number(forecast,-100,300) and _number(trend,0,1000) and trend>0 and forecast>=spec['max_temperature']:
        reason='rising_temperature'
    if tasks<1 or credits<1:reason='resource_pressure'
    return dict(profile=profile,power_source=source,temperature_known=known_temp,battery_known=known_battery,
                memory_known=known_memory,max_tasks=min(spec['max_tasks'],tasks),
                cpu_seconds=min(spec['cpu_seconds'],cpu),max_credits=min(spec['max_credits'],credits),
                max_seconds=spec['max_seconds'],reason=reason)

def preview(queue,spec,state):
    q=normalize(spec);caps=policy(q,state);items=queue.preview(include_operations=True)['tasks']
    selected=[];credits=0;blocked=None
    if caps['reason'] is None:
        for t in items:
            if len(selected)>=caps['max_tasks']:blocked='task_budget';break
            if not t['admissible'] or not set(t['operation_names'])<=ALLOWED:blocked='unsupported_or_inadmissible_plan';break
            if credits+t['credits']>caps['max_credits']:blocked='credit_budget';break
            selected.append(t);credits+=t['credits']
    body=dict(policy=POLICY,spec=q,limits=caps,tasks=selected,total_credits=credits,blocked=blocked)
    return dict(**body,approval_sha256=_hash(body),admissible=bool(selected),
                queue_size=len(items),executed=False,energy_measured=False)

def run(queue,tuner,spec,approval_sha256,confirm,*,events=None,clock=time.monotonic,cpu_clock=time.process_time):
    if confirm is not True:raise ValueError('explicit resource execution required')
    p=preview(queue,spec,tuner.snapshot())
    if p['approval_sha256']!=approval_sha256 or not p['admissible']:raise ValueError('changed or inadmissible resource plan')
    q=p['spec'];initial=p['limits'];start=clock();cpu_start=cpu_clock()
    results=[];spent_credits=0;reason=p['blocked'] or 'selected_tasks_complete'
    def guard(_workers=1):
        if clock()-start>=initial['max_seconds']:raise AdmissionPaused('wall_time_budget')
        current=policy(q,tuner.snapshot())
        if current['reason']:raise AdmissionPaused(current['reason'])
        if cpu_clock()-cpu_start>=min(initial['cpu_seconds'],current['cpu_seconds']):raise AdmissionPaused('process_cpu_budget')
        if len(results)>=current['max_tasks']:raise AdmissionPaused('adaptive_task_budget')
        if spent_credits+task['credits']>min(initial['max_credits'],current['max_credits']):raise AdmissionPaused('adaptive_credit_budget')
    for task in p['tasks']:
        try:
            guard()
            r=queue.run_next(queue.store,events=events,admission_guard=guard,expected_id=task['id'],
                             expected_digest=task['plan_sha256'],allowed_operations=ALLOWED,final_guard=guard)
        except AdmissionPaused as exc:reason=str(exc);break
        except QueueChanged:reason='queue_changed';break
        except PlanBudgetError:reason='plan_credit_budget';break
        results.append(r);spent_credits+=task['credits']
    out=dict(policy=POLICY,processed=len(results),results=results,reason=reason,
             remaining=len(queue.snapshot()['pending']),credits_committed=spent_credits,
             elapsed_wall_seconds=max(0.,clock()-start),elapsed_process_cpu_seconds=max(0.,cpu_clock()-cpu_start),
             timing_scope='server_process_cpu_includes_other_threads_not_children',
             limits=initial,automatic_background=False,automatic_retry=False,energy_measured=False,
             deadline_kind='cooperative_between_operations_and_before_commit')
    out['sha256']=_hash(out)
    return out

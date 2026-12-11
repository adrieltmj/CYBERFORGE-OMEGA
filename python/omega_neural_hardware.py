"""Read-only hardware admission and explicit training configuration proposals."""
from omega_cpu_policy import check_admission,AdmissionPaused
from omega_prometheus_extreme import prepare_training,_count,MAX_WORK
from omega_scale import estimate_scale

MIB=1024**2
CAPS={'eco':(50000,1),'balanced':(125000,4),'performance':(250000,8),'workstation':(MAX_WORK,16)}

def limits(state):
    h=state.get('hardware',{});energy=state.get('energy',{})
    profile=state.get('profile','eco')
    work,batch=CAPS.get(profile,CAPS['eco'])
    free=h.get('available_bytes');cores=h.get('effective_cpus')
    known=type(free) is int and free>=0
    if not known or free<1536*MIB or type(cores) is not int or cores<2:
        work=min(work,50000);batch=1
    elif free<3*1024*MIB:
        work=min(work,125000);batch=min(batch,4)
    energy_cap=energy.get('batch_plan_limit',1)
    if type(energy_cap) is not int or energy_cap<1:energy_cap=1
    batch=min(batch,energy_cap)
    paused=False
    try:check_admission(state)
    except AdmissionPaused:paused=True
    # Treat visible low memory as critical even if reasons are absent.
    if known and free<512*MIB:paused=True
    if paused:work=batch=0
    return dict(profile=profile,work_cap=work,batch_cap=batch,admission_paused=paused,
                available_bytes=free if known else None,
                total_bytes=h.get('total_bytes'),effective_cpus=cores,
                power_source=energy.get('power_source','unknown'),
                temperature_c=state.get('sensors',{}).get('cpu_soc_temperature_c'),
                reasons=list(state.get('reasons',[])),cpu_training_workers=1,
                policy='conservative_heuristic_not_measured_peak')

def preview_adaptive(spec,state,*,target_parameters,weight_bits,probe_gpu=False,gpu_probe=None):
    if type(probe_gpu) is not bool:raise ValueError('invalid GPU probe preference')
    if not isinstance(spec,dict) or set(spec)!={'widths','seed','shuffle_seed','epochs','batch_size','rate','train','validation'}:
        raise ValueError('invalid training specification')
    epochs,batch=spec['epochs'],spec['batch_size']
    if type(epochs) is not int or not 1<=epochs<=100 or type(batch) is not int or not 1<=batch<=16:
        raise ValueError('invalid training schedule')
    # Validate data and architecture even if the original schedule exceeds the work cap.
    base=prepare_training(dict(spec,epochs=1,batch_size=1))['specification']
    cap=limits(state)
    free=cap['available_bytes']
    usable=max(0,(free-512*MIB)//2) if free is not None else None
    scale=estimate_scale(target_parameters,weight_bits,usable or 0)
    if usable is None:
        scale.update(available_bytes=None,weights_fit_by_size_only=None,
                     training_estimate_fits_by_size_only=None,recommendation='memory_unknown')
    route=('remote_or_external_backend_required' if target_parameters>1088 else
           'local_dense_cpu_candidate_only')
    gpu=dict(probed=False,available=None,training_backend_supported=False)
    if probe_gpu:
        if gpu_probe is None:
            from omega_gpu import gpu_capabilities
            gpu_probe=gpu_capabilities
        gpu=dict(probed=True,diagnostic=gpu_probe(),training_backend_supported=False)
    w=base['widths'][:];n=len(base['train']);v=len(base['validation'])
    changes=[];proposal=None
    if not cap['admission_paused']:
        # Preserve feature width and class count. Shrink hidden layers only if
        # a single epoch plus metric passes cannot fit the current work budget.
        while _count(w)*(3*n+2*v)>cap['work_cap'] and any(x>1 for x in w[1:-1]):
            w=[w[0],*(max(1,x//2) for x in w[1:-1]),w[-1]]
        count=_count(w);allowed=(cap['work_cap']//count-2*(n+v))//n
        if allowed>=1:
            e=min(epochs,allowed);b=min(batch,cap['batch_cap'],n)
            candidate=dict(base,widths=w,epochs=e,batch_size=b)
            proposal=prepare_training(candidate)
            for key in ('widths','epochs','batch_size'):
                if candidate[key]!=spec[key]:changes.append(dict(field=key,requested=spec[key],proposed=candidate[key]))
    return dict(schema=1,hardware=cap,proposal=proposal,changes=changes,
                scale_estimate=scale,usable_memory_heuristic_bytes=usable,
                target_route=route,gpu=gpu,executed=False,remote_called=False,
                training_runtime_certified=False,
                limitation='Local dense CPU only. Work cap is a policy proxy, not FLOPs, time or peak memory. Target model size is illustrative, not the architecture of the local proposal. GPU diagnostic does not enable GPU training. No rental or remote submission.')

def adaptive_guard(state,prepared):
    check_admission(state)
    cap=limits(state);s=prepared['specification']
    if cap['admission_paused'] or prepared['work_units']>cap['work_cap'] or s['batch_size']>cap['batch_cap']:
        raise AdmissionPaused('adaptive neural budget reduced; prepare a smaller configuration')

def run_adaptive(store,tuner,spec,training_sha256,confirm):
    if confirm is not True:raise ValueError('explicit training authorization required')
    p=prepare_training(spec)
    if p['training_sha256']!=training_sha256:raise ValueError('training configuration changed')
    guard=lambda:adaptive_guard(tuner.snapshot(),p)
    guard()
    r=store.run(tuner,spec,training_sha256,True,admission_guard=guard)
    return dict(**r,adaptive_policy='conservative_heuristic_not_measured_peak',
                schedule_changed_during_training=False)

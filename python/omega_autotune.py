"""Conservative adaptive policy. Never changes OS clocks, scientific inputs or precision."""
import copy
import math
import os
import platform
import threading
import time
from pathlib import Path
from omega_hardware_live import HardwareSampler
from omega_scheduler import ELASTIC_WORKERS,preview_schedule,run_parallel_plan
from omega_performance_memory import PerformanceMemory
from omega_energy import energy_policy,MODES
from omega_thermal import ThermalGovernor
from omega_cpu_policy import (cpu_capacity,cgroup_paths,worker_budget,batch_credit_budget,
                              check_admission,execution_summary,AdmissionPaused)
from omega_workbench import run_plan

MIB=1024**2
GIB=1024**3
PROFILES={
    'eco':dict(workers=1,frame_ms=250,canvas_dpr=1.,poll_ms=5000),
    'balanced':dict(workers=2,frame_ms=100,canvas_dpr=1.25,poll_ms=2500),
    'performance':dict(workers=3,frame_ms=65,canvas_dpr=1.5,poll_ms=1500),
    'workstation':dict(workers=4,frame_ms=40,canvas_dpr=2.,poll_ms=1500),
}
ORDER=tuple(PROFILES)


def _read(path):
    try:
        with path.open(encoding='ascii') as f: return f.read(4096).strip()
    except (OSError,UnicodeError): return ''


def _positive(value):
    try:
        n=int(value)
        return n if 0<n<2**60 else None
    except (ValueError,TypeError): return None


def _cgroups(root=Path('/')):
    """Read cgroup v2 ancestors when visible; no privileged access."""
    paths=cgroup_paths(root)
    quota=[];limits=[];remaining=[]
    for path in paths:
        fields=_read(path/'cpu.max').split()
        if len(fields)==2:
            a,b=map(_positive,fields)
            if a is not None and b is not None: quota.append(max(1,a//b))
        cap=_positive(_read(path/'memory.max'))
        if cap is not None:
            limits.append(cap)
            raw=_read(path/'memory.current')
            if raw.isdigit(): remaining.append(max(0,cap-int(raw)))
    return dict(cpu_quota=min(quota,default=None),memory_limit=min(limits,default=None),
                memory_remaining=min(remaining,default=None))


def _windows_memory():
    if os.name!='nt': return None,None
    try:
        import ctypes
        class Memory(ctypes.Structure):
            _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[
                (name,ctypes.c_ulonglong) for name in ('total','available','page_total','page_available','virtual_total','virtual_available','extended')]
        state=Memory();state.length=ctypes.sizeof(state)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(state)):
            return int(state.total),int(state.available)
    except (AttributeError,OSError,ValueError): pass
    return None,None


def _physical_memory():
    try:
        pages=os.sysconf('SC_PHYS_PAGES');size=os.sysconf('SC_PAGE_SIZE')
        if pages>0 and size>0: return pages*size
    except (AttributeError,ValueError,OSError): pass
    return None


def hardware_snapshot(sensors,root=Path('/')):
    capacity=cpu_capacity(root)
    count=capacity['effective_cpus']
    cg=_cgroups(root)
    total=sensors.get('host_memory_total_bytes')
    available=sensors.get('host_memory_available_bytes')
    if os.name=='nt' and (total is None or available is None):
        total,available=_windows_memory()
    if total is None: total=_physical_memory()
    if cg['memory_limit'] is not None: total=min(total,cg['memory_limit']) if total is not None else cg['memory_limit']
    if cg['memory_remaining'] is not None:
        available=min(available,cg['memory_remaining']) if available is not None else cg['memory_remaining']
    if available is not None and total is not None: available=min(available,total)
    return dict(platform=platform.system(),architecture=platform.machine(),
                logical_cpus=os.cpu_count(),effective_cpus=count,cpu_capacity=capacity,total_bytes=total,
                available_bytes=available,cgroup=cg)


def decide(h,s):
    """Separate capacity classification from transient pressure; unknown is not zero."""
    cores=h['effective_cpus'];total=h['total_bytes'];free=h['available_bytes']
    if cores>=12 and total is not None and total>=12*GIB: level=3
    elif cores>=6 and total is not None and total>=6*GIB: level=2
    elif cores>=3 and total is not None and total>=3*GIB: level=1
    else: level=0
    reasons=[]
    if total is None: reasons.append('memory_total_unknown')
    if free is None:
        level=min(level,1);reasons.append('memory_available_unknown')
    elif free<512*MIB:
        level=0;reasons.append('critical_memory')
    elif free<1536*MIB:
        level=min(level,1);reasons.append('limited_memory')
    elif free<3*GIB:
        level=min(level,2);reasons.append('memory_reserve')
    for key,critical,warning,reason in (
        ('cpu_soc_temperature_c',82,72,'thermal_pressure'),
        ('host_cpu_percent',90,75,'cpu_pressure')):
        value=s.get(key)
        if type(value) in (int,float) and math.isfinite(value):
            if value>=critical: level=0;reasons.append(reason)
            elif value>=warning: level=max(0,level-1);reasons.append(reason)
    battery=s.get('battery_percent')
    if type(battery) in (int,float) and battery<=20:
        level=0;reasons.append('battery_low')
    return level,reasons


class AutoTuner:
    def __init__(self,sampler=None,probe=hardware_snapshot,clock=time.monotonic):
        self.sampler=sampler or HardwareSampler()
        self.probe=probe;self.clock=clock;self.lock=threading.RLock()
        self.current=None;self.last=None;self.cool=0;self.last_route=None
        self.memory=PerformanceMemory()
        self.energy_mode='auto'
        self.thermal=ThermalGovernor()
        self.mobile=False
        self.mobile_provider=None
        self.snapshot()  # real startup diagnosis, no benchmark or GPU import

    def configure_mobile(self,provider=None):
        if provider is not None and not callable(provider):raise ValueError('invalid mobile provider')
        with self.lock:
            self.mobile=True;self.mobile_provider=provider
            self.last=None;self.cool=0
            return self.snapshot()

    def set_energy_mode(self,mode):
        if mode not in MODES: raise ValueError('invalid energy preference')
        with self.lock:
            self.energy_mode=mode;self.last=None;self.cool=0
            return self.snapshot()

    def snapshot(self):
        with self.lock:
            now=self.clock()
            if self.last is not None and 0<=now-self.last<3:
                return copy.deepcopy(self.current)
            sensors=self.sampler.sample();hardware=self.probe(sensors)
            mobile=None
            if self.mobile:
                from omega_hypercore_mobile import evaluate,constrain_hardware
                mobile=evaluate(self.mobile_provider)
                hardware=constrain_hardware(hardware,mobile['signals'])
            target,reasons=decide(hardware,sensors)
            energy=energy_policy(sensors,self.energy_mode)
            thermal=self.thermal.observe(sensors.get('cpu_soc_temperature_c'),now)
            target=min(target,energy['profile_cap'],thermal['profile_cap'])
            if thermal['pause_long_work']:
                energy['pause_long_work']=True
                energy['pause_reasons']=list(dict.fromkeys(energy['pause_reasons']+['thermal_cooldown']))
            energy['batch_plan_limit']=min(energy['batch_plan_limit'],(1,4,8,16)[thermal['profile_cap']])
            reasons=list(dict.fromkeys(reasons+energy['reasons']+([] if thermal['reason']=='normal' else ['thermal_'+thermal['reason']])))
            if mobile is not None:
                target=min(target,mobile['profile_cap'])
                reasons=list(dict.fromkeys(reasons+mobile['reasons']))
                energy['profile_cap']=min(energy['profile_cap'],mobile['profile_cap'])
                energy['batch_plan_limit']=min(energy['batch_plan_limit'],(1,4,8,16)[target])
                if mobile['pause_reasons']:
                    energy['pause_long_work']=True
                    energy['pause_reasons']=list(dict.fromkeys(energy['pause_reasons']+mobile['pause_reasons']))
            old=ORDER.index(self.current['profile']) if self.current else target
            if target<old:
                old=target;self.cool=0
            elif target>old:
                self.cool+=1
                if self.cool>=3: old+=1;self.cool=0
            else: self.cool=0
            profile=ORDER[old];limits=dict(PROFILES[profile])
            if profile=='workstation': limits['workers']=ELASTIC_WORKERS
            if mobile is not None:limits['workers']=min(limits['workers'],mobile['worker_ceiling'])
            resources=worker_budget(hardware,limits['workers'],ELASTIC_WORKERS)
            limits['workers']=resources['workers']
            limits['batch_credit_limit']=batch_credit_budget(limits['workers'],hardware['available_bytes'])
            if mobile is not None:
                limits['batch_credit_limit']=min(limits['batch_credit_limit'],mobile['batch_credit_ceiling'])
            self.current=dict(schema=1,profile=profile,target_profile=ORDER[target],limits=limits,
                hardware=hardware,sensors=sensors,reasons=reasons,
                recovery_samples_remaining=max(0,3-self.cool) if target>old else 0,
                gpu_policy='explicit_only',last_execution=self.last_route,performance_memory=self.memory.summary(),
                energy=energy,thermal=thermal,cpu_resources=resources,policy='adaptive_cpu_v4')
            if mobile is not None:self.current['mobile_runtime']=mobile
            self.last=now
            return copy.deepcopy(self.current)

    def execute(self,plan,*,budget,events=None,mode='auto',protect_serial=False):
        if mode not in ('auto','serial') or type(protect_serial) is not bool: raise ValueError('invalid execution mode')
        protected=mode=='auto' or protect_serial
        state=self.snapshot();workers=state['limits']['workers']
        if protected:
            check_admission(state)
        # Preserve inputs and exact report schema. Small jobs and observer/GPU
        # operations retain the ordinary serial executor.
        from omega_scheduler import PARALLEL_SAFE
        from omega_workbench import validate_plan
        plan=validate_plan(plan)
        parallel=False;key=None;decision='serial_default'
        batch_limit=state['limits']['batch_credit_limit']
        if mode=='auto' and workers>1 and all(b['operation'] in PARALLEL_SAFE for b in plan):
            schedule=preview_schedule(plan,workers,budget,worker_cap=ELASTIC_WORKERS,batch_credit_limit=batch_limit)
            if any(b['mode']=='process' and b['credits']>=8 for b in schedule['batches']):
                key=self.memory.key(plan,state['profile'],workers)
                with self.lock:
                    selected,decision=self.memory.choose(key)
                parallel=selected=='parallel_cpu'
        route='parallel_cpu' if parallel else 'serial_cpu'
        used_workers=workers if parallel else 1
        def record(status,elapsed):
            with self.lock:
                self.last_route=execution_summary(route,used_workers,state['profile'],decision,status,elapsed)
                if self.current is not None: self.current['last_execution']=dict(self.last_route)
        def guard(required_workers=1):
            if protected:
                check_admission(self.snapshot(),required_workers)
        def guard_batch(credits):
            current=self.snapshot()
            check_admission(current)
            if credits>current['limits']['batch_credit_limit']:
                raise AdmissionPaused('adaptive batch credit limit reduced')
        started=self.clock()
        record('running',0.)
        # Never retry a paused or failed scientific experiment automatically.
        try:
            if parallel:
                result=run_parallel_plan(plan,workers,budget=budget,events=events,worker_cap=ELASTIC_WORKERS,batch_credit_limit=batch_limit,admission_guard=guard,batch_guard=guard_batch)
            else:
                result=run_plan(plan,budget=budget,events=events,admission_guard=guard if protected else None)
                if protected:guard()
        except AdmissionPaused:
            record('paused',self.clock()-started)
            raise
        except BaseException:
            record('aborted',self.clock()-started)
            raise
        record('completed' if all(r['status']=='ok' for r in result['report']['results']) else 'completed_with_errors',self.clock()-started)
        if key is not None and all(r['status']=='ok' for r in result['report']['results']):
            with self.lock:
                self.memory.record(key,route,self.clock()-started)
                self.current['performance_memory']=self.memory.summary()
        return result

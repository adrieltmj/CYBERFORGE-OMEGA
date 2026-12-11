"""Bounded scientific CPU resource policy; read-only host observation."""
import math
import os
from pathlib import Path,PurePosixPath

MIB=1024**2
WORKER_RESERVE=256*MIB
HOST_RESERVE=512*MIB

def _read(path):
    try:
        with path.open(encoding='ascii') as stream:
            return stream.read(4096).strip()
    except (OSError,UnicodeError):
        return ''

def cgroup_paths(root=Path('/')):
    """Interpret Linux cgroup paths as POSIX syntax even on a Windows test host."""
    root=Path(root);base=root/'sys/fs/cgroup'
    paths=[base]
    for line in _read(root/'proc/self/cgroup').splitlines():
        if not line.startswith('0::/'): continue
        parts=PurePosixPath(line[3:]).parts
        if not parts or parts[0]!='/' or len(parts)>32: continue
        if any(p=='..' or '\\' in p or ':' in p for p in parts[1:]): continue
        current=base
        for part in parts[1:]:
            current=current/part
            paths.append(current)
    return tuple(dict.fromkeys(paths))

def cpu_quota(root=Path('/')):
    paths=cgroup_paths(root)
    limits=[]
    for path in paths:
        fields=_read(path/'cpu.max').split()
        if len(fields)!=2: continue
        try:
            quota,period=map(int,fields)
            if 0<quota<2**60 and 0<period<2**60:
                limits.append(max(1,quota//period))
        except ValueError:
            continue
    return min(limits,default=None)

def cpu_capacity(root=Path('/')):
    count=max(1,getattr(os,'process_cpu_count',os.cpu_count)() or 1)
    affinity=None
    try:
        affinity=max(1,len(os.sched_getaffinity(0)))
        count=min(count,affinity)
    except (AttributeError,OSError,NotImplementedError):
        pass
    quota=cpu_quota(root)
    if quota is not None: count=min(count,quota)
    return dict(effective_cpus=count,affinity_cpus=affinity,cgroup_cpu_quota=quota)

def worker_budget(hardware,profile_workers,ceiling=16):
    if type(profile_workers) is not int or not 1<=profile_workers<=ceiling:
        raise ValueError('invalid profile worker ceiling')
    cores=hardware['effective_cpus']
    if type(cores) is not int or cores<1:
        raise ValueError('invalid effective CPU capacity')
    available=hardware.get('available_bytes')
    known=type(available) is int and available>=0
    memory_limit=max(1,(available-HOST_RESERVE)//WORKER_RESERVE) if known else 1
    cpu_limit=max(1,cores-1)
    workers=min(ceiling,profile_workers,cpu_limit,memory_limit)
    return dict(workers=workers,cpu_limit=cpu_limit,memory_limit=memory_limit,
                memory_known=known,host_reserve_bytes=HOST_RESERVE,
                worker_reserve_bytes=WORKER_RESERVE,
                memory_policy='heuristic_not_measured_peak')

def batch_credit_budget(workers,available):
    if type(workers) is not int or not 1<=workers<=16:
        raise ValueError('invalid worker count')
    limit=min(128,max(24,workers*8))
    if type(available) is not int or available<1536*MIB:
        return 24
    if available<3*1024*MIB:
        return min(limit,48)
    return limit

class AdmissionPaused(ValueError):
    """A new scientific work unit was not admitted under current pressure."""

def check_admission(state,required_workers=1):
    if state.get('energy',{}).get('pause_long_work',False):
        raise AdmissionPaused('critical energy or thermal pressure; calculation paused')
    if 'critical_memory' in state.get('reasons',()):
        raise AdmissionPaused('critical memory pressure; calculation paused')
    if state['limits']['workers']<required_workers:
        raise AdmissionPaused('available worker budget reduced; calculation paused')

def execution_summary(route,workers,profile,decision,status,seconds):
    return dict(route=route,workers=workers,profile=profile,decision=decision,
                status=status,elapsed_seconds=round(max(0.,seconds),6)
                if type(seconds) in (int,float) and math.isfinite(seconds) else None,
                timing_scope='wall_time_not_cpu_time')

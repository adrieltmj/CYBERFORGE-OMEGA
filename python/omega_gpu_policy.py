"""Bounded GPU admission estimates; no runtime import or device activation."""
from contextlib import contextmanager
from threading import Lock

MIB=1024*1024
MAX_DEVICES=8
MAX_MEMORY_MIB=256
RESERVE_BYTES=32*MIB
_DEVICE_LOCKS=tuple(Lock() for _ in range(MAX_DEVICES))

def settings(device,memory_mib):
    if type(device) is not int or not 0<=device<MAX_DEVICES:
        raise ValueError('invalid GPU index')
    if type(memory_mib) is not int or not 1<=memory_mib<=MAX_MEMORY_MIB:
        raise ValueError('invalid tensor memory budget')

def matmul_estimate(rows,inner,cols):
    if any(type(n) is not int or not 1<=n<=128 for n in (rows,inner,cols)):
        raise ValueError('invalid matrix dimensions')
    if rows*inner+inner*cols>2048 or rows*cols>1024:
        raise ValueError('matrix input or result budget exceeded')
    return 8*(rows*inner+inner*cols+rows*cols)

def memory_admission(required,free,memory_mib):
    settings(0,memory_mib)
    if type(required) is not int or required<1:
        raise ValueError('invalid tensor estimate')
    if type(free) is not int or free<0:
        raise ValueError('invalid GPU free memory')
    limit=memory_mib*MIB
    reason=('user_tensor_budget' if required>limit else
            'device_reserve' if required+RESERVE_BYTES>free else None)
    return dict(admissible=reason is None,reason=reason,tensor_bytes=required,
                tensor_limit_bytes=limit,device_free_bytes=free,
                reserve_bytes=RESERVE_BYTES,scope='tensor_estimate_not_allocator_peak')

def choose_device(devices,required,memory_mib):
    """Select among observed devices; a recommendation is not a reservation."""
    if not isinstance(devices,list) or len(devices)>MAX_DEVICES:
        raise ValueError('invalid GPU device list')
    candidates=[];seen=set()
    for d in devices:
        if not isinstance(d,dict): raise ValueError('invalid GPU device')
        idx=d.get('index')
        settings(idx,memory_mib)
        if idx in seen: raise ValueError('duplicate GPU device')
        seen.add(idx)
        free=d.get('free_bytes')
        if type(free) is not int or free<0: continue
        admission=memory_admission(required,free,memory_mib)
        candidates.append(dict(index=idx,**admission))
    eligible=[d for d in candidates if d['admissible']]
    best=max(eligible,key=lambda d:(d['device_free_bytes'],-d['index']),default=None)
    return dict(recommended_device=best['index'] if best else None,
                candidates=candidates,selection='largest_observed_free_memory',
                reservation=False)

@contextmanager
def device_slot(device):
    settings(device,1)
    lock=_DEVICE_LOCKS[device]
    if not lock.acquire(blocking=False):
        raise ValueError('GPU device busy in this process')
    try:
        yield
    finally:
        lock.release()

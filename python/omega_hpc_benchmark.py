"""Bounded, opt-in end-to-end scientific matrix benchmark."""
import argparse
import json
import math
import platform
import statistics
import time
import tracemalloc
from omega_hpc import hpc_matmul, _numpy, native_module
from omega_hpc_memory import blocked_matmul
from omega_hpc_tensor import tensor_capabilities

DEFAULT = ('python', 'python-blocked', 'numpy', 'rust-native', 'rust-lanes', 'torch-cpu')
BACKENDS = DEFAULT + ('cuda',)


def _resolve(name):
    if name == 'python-blocked':
        return blocked_matmul
    if name == 'numpy' and _numpy() is None:
        return None
    if name in ('rust-native', 'rust-lanes'):
        native = native_module()
        method = getattr(native, 'matmul_lanes' if name == 'rust-lanes' else 'matmul', None)
        if not callable(method):
            return None
        if name == 'rust-lanes':
            return lambda a,b: {'values': method(a,b)}
    if name in ('torch-cpu', 'cuda') and not tensor_capabilities()[name]:
        return None
    return lambda a,b: hpc_matmul(a,b,name)


def _error(result, expected):
    values = result['values']
    if (not isinstance(values, list) or len(values) != len(expected)
            or any(not isinstance(row, list) or len(row) != len(ref)
                   for row,ref in zip(values,expected))):
        raise ValueError('invalid shape')
    errors = []
    for row,ref in zip(values,expected):
        for x,y in zip(row,ref):
            if type(x) not in (int,float) or not math.isfinite(x):
                raise ValueError('invalid numeric output')
            delta = abs(x-y)
            if delta > 1e-10 + 1e-12*abs(y):
                raise ValueError('reference mismatch')
            errors.append(delta)
    return max(errors)


def benchmark(size=32, repeats=5, backends=DEFAULT, trace_memory=False):
    if type(size) is not int or not 2 <= size <= 64:
        raise ValueError('invalid size')
    if type(repeats) is not int or not 1 <= repeats <= 9:
        raise ValueError('invalid repeats')
    if (not isinstance(backends,(tuple,list)) or not 1 <= len(backends) <= len(BACKENDS)
            or any(type(x) is not str or x not in BACKENDS for x in backends)
            or len(set(backends)) != len(backends) or type(trace_memory) is not bool):
        raise ValueError('invalid benchmark options')
    if trace_memory and tracemalloc.is_tracing():
        raise ValueError('memory tracer already active')
    a = [[((i*17+j*13)%31-15)/17 for j in range(size)] for i in range(size)]
    b = [[((i*11+j*7)%29-14)/19 for j in range(size)] for i in range(size)]
    expected = [[math.fsum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
    cases=[]
    for name in backends:
        try:
            compute = _resolve(name)
            if compute is None:
                cases.append({'backend':name,'status':'unavailable'})
                continue
            errors=[_error(compute(a,b),expected)]  # warm-up, not timed
            times=[]
            for _ in range(repeats):
                start=time.perf_counter_ns()
                result=compute(a,b)
                times.append((time.perf_counter_ns()-start)/1e6)
                errors.append(_error(result,expected))
            row={'backend':name,'status':'verified','median_ms':statistics.median(times),
                 'min_ms':min(times),'max_ms':max(times),'max_abs_error':max(errors)}
            if 'packed_workspace_bytes' in result:
                row['packed_workspace_bytes']=result['packed_workspace_bytes']
            if trace_memory:
                tracemalloc.start()
                try:
                    measured=compute(a,b)
                    _,peak=tracemalloc.get_traced_memory()
                finally:
                    tracemalloc.stop()
                _error(measured,expected)
                row['python_traced_peak_bytes']=peak
            cases.append(row)
        except (ValueError, TypeError, RuntimeError, OSError, ArithmeticError, ImportError, KeyError) as exc:
            cases.append({'backend':name,'status':'failed','error':type(exc).__name__})
    baseline=next((x['median_ms'] for x in cases if x['backend']=='python' and x['status']=='verified'),None)
    for row in cases:
        if baseline is not None and row['status']=='verified' and row['median_ms']>0:
            row['speedup_vs_python']=baseline/row['median_ms']
    return {'schema':1,'size':size,'repeats':repeats,'python':platform.python_version(),
            'machine':platform.machine(),'timing':'warm_end_to_end_ms_excluding_reference_check',
            'memory_scope':'Python tracemalloc only; excludes untracked native/GPU allocations' if trace_memory else 'not measured',
            'cases':cases,'passed':any(x['status']=='verified' for x in cases) and not any(x['status']=='failed' for x in cases),
            'all_requested_verified':all(x['status']=='verified' for x in cases)}


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--size',type=int,default=32)
    p.add_argument('--repeats',type=int,default=5)
    p.add_argument('--backends',nargs='+',choices=BACKENDS,default=DEFAULT)
    p.add_argument('--trace-memory',action='store_true')
    args=p.parse_args()
    report=benchmark(args.size,args.repeats,args.backends,args.trace_memory)
    print(json.dumps(report,indent=2,allow_nan=False))
    raise SystemExit(0 if report['passed'] else 1)

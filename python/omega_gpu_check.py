"""Explicit bounded scientific float64 CPU/CUDA comparison; no fallback."""
import argparse
import json
import math
import statistics
import time
from omega_hpc import hpc_matmul
from omega_hpc_tensor import _torch, _cuda_available


def _cuda_snapshot(torch):
    """Inspect the current CUDA device; memory availability is a snapshot."""
    index = torch.cuda.current_device()
    if type(index) is not int or index < 0:
        raise ValueError('invalid CUDA device index')
    properties = torch.cuda.get_device_properties(index)
    free, total = torch.cuda.mem_get_info(index)
    if (type(free) is not int or type(total) is not int
            or total <= 0 or not 0 <= free <= total):
        raise ValueError('invalid CUDA memory information')
    name = properties.name
    major, minor = properties.major, properties.minor
    if (not isinstance(name, str) or not name or len(name) > 256
            or type(major) is not int or type(minor) is not int
            or major < 0 or minor < 0):
        raise ValueError('invalid CUDA device properties')
    return {'device_index': index, 'device_name': name,
            'compute_capability': [major, minor],
            'free_device_bytes': free, 'total_device_bytes': total}


def check_gpu(size=32, backend='torch-cpu', payload_limit=98304, repeats=3):
    if type(size) is not int or not 2 <= size <= 64:
        raise ValueError('invalid size')
    if backend not in ('torch-cpu', 'cuda'):
        raise ValueError('invalid backend')
    if type(payload_limit) is not int or not 24 <= payload_limit <= 98304:
        raise ValueError('invalid payload limit')
    if type(repeats) is not int or not 1 <= repeats <= 5:
        raise ValueError('invalid repeat count')
    payload = 3*size*size*8
    report = {'backend':backend, 'size':size, 'dtype':'float64',
              'tensor_payload_bytes':payload, 'payload_limit_bytes':payload_limit,
              'device_index':None, 'device_name':None, 'compute_capability':None,
              'free_device_bytes':None, 'total_device_bytes':None, 'repeats':repeats}
    if payload > payload_limit:
        return dict(report, status='rejected', reason='payload_budget')
    torch = _torch()
    if torch is None or (backend == 'cuda' and not _cuda_available(torch)):
        return dict(report, status='unavailable', reason='backend_unavailable')
    try:
        if backend == 'cuda':
            report.update(_cuda_snapshot(torch))
            if report['free_device_bytes'] < payload:
                return dict(report, status='rejected', reason='device_free_memory')
        a = [[((i*17+j*7)%31-15)/13 for j in range(size)] for i in range(size)]
        b = [[((i*11+j*3)%29-14)/17 for j in range(size)] for i in range(size)]
        expected = [[math.fsum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
        def measured_call():
            if backend == 'cuda' and torch.cuda.current_device() != report['device_index']:
                raise ValueError('CUDA device changed before calculation')
            start = time.perf_counter_ns()
            result = hpc_matmul(a,b,backend)
            elapsed = (time.perf_counter_ns()-start)/1e6
            if backend == 'cuda' and torch.cuda.current_device() != report['device_index']:
                raise ValueError('CUDA device changed during calculation')
            if result['backend'] != backend or result.get('dtype') != 'float64':
                raise ValueError('unexpected backend or dtype')
            values = result['values']
            if (not isinstance(values,list) or len(values)!=size
                    or any(not isinstance(row,list) or len(row)!=size for row in values)
                    or any(type(x) not in (int,float) or not math.isfinite(x) for row in values for x in row)):
                raise ValueError('invalid matrix output')
            error = max(abs(x-y) for row,ref in zip(values,expected) for x,y in zip(row,ref))
            if not math.isfinite(error):
                raise ValueError('nonfinite reference error')
            return elapsed,error
        warmup = measured_call()
        trials = [measured_call() for _ in range(repeats)]
        error = max(warmup[1], *(e for _,e in trials))
        return dict(report, status='verified' if error <= 1e-10 else 'failed',
                    max_abs_error=error, tolerance=1e-10,
                    median_ms=statistics.median(t for t,_ in trials),
                    timing_scope='end_to_end_python_call_ms')
    except (ValueError, TypeError, RuntimeError, OSError, ArithmeticError, KeyError) as exc:
        return dict(report, status='failed', reason=type(exc).__name__)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--size', type=int, default=32)
    parser.add_argument('--backend', choices=('torch-cpu','cuda'), default='torch-cpu')
    parser.add_argument('--payload-limit', type=int, default=98304)
    parser.add_argument('--repeats', type=int, default=3)
    args = parser.parse_args()
    report = check_gpu(args.size,args.backend,args.payload_limit,args.repeats)
    print(json.dumps(report, indent=2, allow_nan=False))
    return {'verified':0, 'failed':1, 'unavailable':2, 'rejected':3}[report['status']]


if __name__ == '__main__':
    raise SystemExit(main())

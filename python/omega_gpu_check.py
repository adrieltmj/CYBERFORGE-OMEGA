"""Explicit bounded scientific float64 CPU/CUDA comparison; no fallback."""
import argparse
import json
import math
from omega_hpc import hpc_matmul
from omega_hpc_tensor import _torch, _cuda_available


def check_gpu(size=32, backend='torch-cpu', payload_limit=98304):
    if type(size) is not int or not 2 <= size <= 64:
        raise ValueError('invalid size')
    if backend not in ('torch-cpu', 'cuda'):
        raise ValueError('invalid backend')
    if type(payload_limit) is not int or not 24 <= payload_limit <= 98304:
        raise ValueError('invalid payload limit')
    payload = 3*size*size*8
    report = {'backend':backend, 'size':size, 'dtype':'float64',
              'tensor_payload_bytes':payload, 'payload_limit_bytes':payload_limit,
              'free_device_bytes':None}
    if payload > payload_limit:
        return dict(report, status='rejected', reason='payload_budget')
    torch = _torch()
    if torch is None or (backend == 'cuda' and not _cuda_available(torch)):
        return dict(report, status='unavailable', reason='backend_unavailable')
    try:
        if backend == 'cuda':
            free, _ = torch.cuda.mem_get_info()
            report['free_device_bytes'] = int(free)
            if free < payload:
                return dict(report, status='rejected', reason='device_free_memory')
        a = [[((i*17+j*7)%31-15)/13 for j in range(size)] for i in range(size)]
        b = [[((i*11+j*3)%29-14)/17 for j in range(size)] for i in range(size)]
        expected = [[math.fsum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
        result = hpc_matmul(a,b,backend)
        if result['backend'] != backend:
            raise ValueError('unexpected backend')
        errors = [abs(x-y) for row,ref in zip(result['values'],expected) for x,y in zip(row,ref)]
        error = max(errors)
        return dict(report, status='verified' if error <= 1e-10 else 'failed',
                    max_abs_error=error, tolerance=1e-10)
    except (ValueError, TypeError, RuntimeError, OSError, ArithmeticError) as exc:
        return dict(report, status='failed', reason=type(exc).__name__)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--size', type=int, default=32)
    parser.add_argument('--backend', choices=('torch-cpu','cuda'), default='torch-cpu')
    parser.add_argument('--payload-limit', type=int, default=98304)
    args = parser.parse_args()
    report = check_gpu(args.size,args.backend,args.payload_limit)
    print(json.dumps(report, indent=2, allow_nan=False))
    return {'verified':0, 'failed':1, 'unavailable':2, 'rejected':3}[report['status']]


if __name__ == '__main__':
    raise SystemExit(main())

"""Bounded batch SVD using independent local worker processes."""
import multiprocessing as mp
import os
from concurrent.futures import ProcessPoolExecutor
from omega_svd import compact_svd


def _solve(matrix):
    try:
        return {'status': 'ok', 'result': compact_svd(matrix)}
    except (ValueError, ArithmeticError):
        return {'status': 'error', 'error': 'invalid matrix or numerical budget'}


def parallel_svd(matrices, workers=1):
    """Ordered independent SVDs; process parallelism is explicitly opt-in."""
    if type(workers) is not int or not 1 <= workers <= 4:
        raise ValueError('expected 1 to 4 workers')
    if not isinstance(matrices, list) or not 1 <= len(matrices) <= 4:
        raise ValueError('expected 1 to 4 matrices')
    inputs = []
    for a in matrices:
        if not isinstance(a, list) or not 1 <= len(a) <= 16:
            raise ValueError('invalid matrix row budget')
        if any(not isinstance(r, list) or not 1 <= len(r) <= 16 for r in a):
            raise ValueError('invalid matrix column budget')
        if any(type(x) not in (int,float) or not -1e6 <= x <= 1e6 for r in a for x in r):
            raise ValueError('invalid matrix values')
        inputs.append([[float(x) for x in r] for r in a])
    cpu_count = getattr(os, 'process_cpu_count', os.cpu_count)() or 1
    count = min(workers, len(inputs), cpu_count)
    if count == 1:
        return {'backend': 'serial', 'worker_limit': 1, 'results': list(map(_solve, inputs))}
    try:
        with ProcessPoolExecutor(max_workers=count, mp_context=mp.get_context('spawn')) as pool:
            results = list(pool.map(_solve, inputs))
    except (OSError, RuntimeError, ImportError) as exc:
        raise ValueError('local process backend unavailable') from exc
    return {'backend': 'process', 'worker_limit': count, 'results': results}

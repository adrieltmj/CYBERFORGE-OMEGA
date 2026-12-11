"""Bounded CPU matrix multiplication and reproducible backend comparisons."""
import math
import platform
import statistics
import time
from omega_hpc_native import native_matmul, native_module
from omega_hpc_policy import select_cpu_backend
from omega_hpc_contract import matrix_workload, MAX_DIMENSION, CPU_AUTO_THRESHOLD
from omega_hpc_tensor import tensor_matmul


def _numpy():
    try:
        import numpy
    except (ImportError, OSError):
        return None
    return numpy


def _matrix(value):
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_DIMENSION:
        raise ValueError('invalid matrix height')
    if not isinstance(value[0], list) or not 1 <= len(value[0]) <= MAX_DIMENSION:
        raise ValueError('invalid matrix width')
    width = len(value[0])
    if any(not isinstance(row, list) or len(row) != width for row in value):
        raise ValueError('ragged matrix')
    if any(type(x) not in (int, float) or not -1e6 <= x <= 1e6 for row in value for x in row):
        raise ValueError('invalid matrix value')
    return [[float(x) for x in row] for row in value]


def preview_matmul(rows, inner, columns, backend='auto'):
    """Resolve the existing routing policy without running a calculation.

    Auto may probe optional CPU packages. Explicit backends are not probed.
    Availability of a package does not verify its numerical or hardware behavior.
    """
    report = matrix_workload(rows, inner, columns, backend)
    selected = backend
    reason = 'explicit_request'
    availability = 'builtin' if backend == 'python' else 'not_checked'
    if backend == 'auto':
        if report['scalar_products'] < CPU_AUTO_THRESHOLD:
            selected, reason, availability = 'python', 'small_workload', 'builtin'
        else:
            numpy_available = _numpy() is not None
            native_available = not numpy_available and native_module() is not None
            selected = select_cpu_backend(rows, inner, columns, numpy_available, native_available)
            if selected == 'python':
                reason, availability = 'no_optional_cpu_backend', 'builtin'
            else:
                reason, availability = 'optional_cpu_backend', 'package_probe_passed'
    return dict(report, selected_backend=selected, selection_reason=reason,
                availability=availability, calculation_executed=False,
                hardware_verified=False)


def hpc_matmul(left, right, backend='python'):
    """Explicit CPU/CUDA selection or opt-in automatic CPU selection."""
    a, b = _matrix(left), _matrix(right)
    if len(a[0]) != len(b):
        raise ValueError('incompatible dimensions')
    backend = preview_matmul(len(a), len(a[0]), len(b[0]), backend)['selected_backend']
    if backend == 'python':
        columns = list(zip(*b))
        values = [[math.fsum(x*y for x,y in zip(row,col)) for col in columns] for row in a]
    elif backend == 'numpy':
        np = _numpy()
        if np is None:
            raise ValueError('NumPy backend unavailable')
        try:
            values = (np.asarray(a, dtype=np.float64) @ np.asarray(b, dtype=np.float64)).tolist()
        except (RuntimeError, OSError, TypeError, ArithmeticError) as exc:
            raise ValueError('NumPy computation failed') from exc
    elif backend == 'rust-native':
        values = native_matmul(a,b)
    elif backend in ('torch-cpu', 'cuda'):
        values = tensor_matmul(a,b,backend)
    else:
        raise ValueError('unknown backend')
    if (not isinstance(values, list) or len(values) != len(a)
            or any(not isinstance(row, list) or len(row) != len(b[0]) for row in values)
            or any(type(x) not in (int, float) or not math.isfinite(x)
                   for row in values for x in row)):
        raise ValueError('invalid matrix output')
    return {'backend': backend, 'dtype': 'float64', 'values': values}


def compare_cpu(size=32, repeats=5):
    """Time complete calls including input conversion; validate against Python."""
    if type(size) is not int or not 2 <= size <= 64:
        raise ValueError('invalid benchmark size')
    if type(repeats) is not int or not 1 <= repeats <= 9:
        raise ValueError('invalid repeat count')
    a = [[((i*17+j*13)%31-15)/8 for j in range(size)] for i in range(size)]
    b = [[((i*11+j*7)%29-14)/8 for j in range(size)] for i in range(size)]
    reference = hpc_matmul(a,b)['values']
    cases = []
    for backend in ('python','numpy','rust-native'):
        if ((backend == 'numpy' and _numpy() is None)
                or (backend == 'rust-native' and native_module() is None)):
            cases.append({'backend': backend, 'status': 'unavailable'})
            continue
        hpc_matmul(a,b,backend)
        times, errors = [], []
        for _ in range(repeats):
            start = time.perf_counter_ns()
            result = hpc_matmul(a,b,backend)['values']
            times.append((time.perf_counter_ns()-start)/1e6)
            errors.append(max(abs(x-y) for r,s in zip(result,reference) for x,y in zip(r,s)))
        cases.append({'backend':backend,'status':'ok','median_ms':statistics.median(times),
                      'min_ms':min(times),'max_ms':max(times),'max_abs_error':max(errors),
                      'passed':max(errors)<=1e-10})
    return {'size':size,'repeats':repeats,'timing':'end_to_end_cpu_call_ms',
            'python':platform.python_version(),'machine':platform.machine(),
            'cases':cases,'passed':all(c.get('passed',True) for c in cases)}


if __name__ == '__main__':
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--size',type=int,default=32)
    parser.add_argument('--repeats',type=int,default=5)
    args = parser.parse_args()
    report = compare_cpu(args.size,args.repeats)
    print(json.dumps(report,indent=2,allow_nan=False))
    raise SystemExit(0 if report['passed'] else 1)

"""Bounded hardware diagnostics and end-to-end matrix backend measurements."""
import os
import platform
import statistics
import time
from omega_matrix import matrix_product, native_path


def capabilities():
    path = native_path()
    try:
        affinity = len(os.sched_getaffinity(0))
    except (AttributeError, OSError, NotImplementedError):
        affinity = None
    return {'architecture':platform.machine(), 'system':platform.system(),
            'python':platform.python_version(), 'logical_cpus':os.cpu_count(),
            'affinity_cpus':affinity,
            'rust_executable_present':path.is_file() and os.access(path,os.X_OK),
            'gpu_status':'not_tested'}


def compare_backends(repeats=3):
    if type(repeats) is not int or not 1<=repeats<=3:
        raise ValueError('invalid repetition budget')
    hardware = capabilities()
    # Integer-valued 8x8 operands; both backends receive the same inputs.
    a = [[i-j for j in range(8)] for i in range(8)]
    b = [[i+j for j in range(8)] for i in range(8)]
    expected = [[sum(a[i][k]*b[k][j] for k in range(8)) for j in range(8)] for i in range(8)]
    results=[]
    for backend in ('python','rust'):
        if backend=='rust' and not hardware['rust_executable_present']:
            results.append(dict(backend=backend,status='unavailable'))
            continue
        times=[]
        try:
            for _ in range(repeats):
                start=time.perf_counter_ns()
                result=matrix_product(a,b,backend=backend)
                elapsed=(time.perf_counter_ns()-start)/1e6
                if result['backend']!=backend or result['values']!=expected:
                    raise ValueError('reference mismatch')
                times.append(elapsed)
        except (ValueError, OSError, ImportError, TypeError, ArithmeticError):
            results.append(dict(backend=backend,status='failed'))
            continue
        results.append(dict(backend=backend,status='verified',repeats=repeats,
                            median_ms=statistics.median(times),min_ms=min(times),max_ms=max(times)))
    return dict(schema=1,case='integer_matrix_8x8',scope='end_to_end_including_reference_check',
                hardware=hardware,results=results)

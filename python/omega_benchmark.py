"""Fixed, bounded CPU reference benchmarks. Timings exclude validation and warmup."""
import json
import math
import os
import platform
import statistics
import time
from omega_workbench import describe, polynomial, oscillator
from omega_matrix import matrix_product
from omega_numerics import linear_system
from prometheus_resume import linear_fit


def cases():
    identity = [[int(i == j) for j in range(8)] for i in range(8)]
    matrix = [[i*8+j for j in range(8)] for i in range(8)]
    return [
        ('CORE', 'statistics_100', lambda: describe(list(range(1,101))),
         lambda r: max(abs(r['mean']-50.5), abs(r['variance']-833.25)), 1e-10),
        ('TITAN', 'matrix_8x8', lambda: matrix_product(identity,matrix),
         lambda r: max(abs(a-b) for row,ref in zip(r['values'],matrix) for a,b in zip(row,ref)), 1e-10),
        ('NEWTON', 'linear_system_2x2', lambda: linear_system([[0,2],[3,4]],[4,11]),
         lambda r: max(abs(r['solution'][0]-1),abs(r['solution'][1]-2)), 1e-10),
        ('NEWTON', 'polynomial_gradient', lambda: polynomial([1,3,2],2),
         lambda r: max(abs(r['value']-15),abs(r['derivative']-11)), 1e-10),
        ('COSMOS', 'oscillator_100', lambda: oscillator(1,1,1,0,.01,100),
         lambda r: max(abs(r['position_m']-math.cos(1)),abs(r['velocity_m_s']+math.sin(1))), 1e-8),
        ('PROMETHEUS', 'linear_fit_200', lambda: linear_fit([[-2],[-1],[0],[1],[2]],[-3,-1,1,3,5],epochs=200),
         lambda r: r['training_mse_after'], 1e-6),
    ]


def benchmark(repeats=3):
    if type(repeats) is not int or not 1 <= repeats <= 9:
        raise ValueError('repeats must be an integer from 1 to 9')
    results = []
    for module, name, operation, error, tolerance in cases():
        operation()  # warmup
        times, errors = [], []
        for _ in range(repeats):
            start = time.perf_counter_ns()
            result = operation()
            times.append((time.perf_counter_ns()-start)/1e6)
            value = error(result)
            if not math.isfinite(value) or value < 0:
                raise ValueError('invalid benchmark error')
            errors.append(value)
        results.append(dict(module=module,case=name,backend='python',repeats=repeats,
                            median_ms=statistics.median(times),min_ms=min(times),max_ms=max(times),
                            max_error=max(errors),tolerance=tolerance,passed=max(errors)<=tolerance))
    return dict(schema=1, suite='omega-reference-v1', environment=dict(python=platform.python_version(),
                system=platform.system(),machine=platform.machine(),logical_cpus=os.cpu_count()),
                results=results, passed=all(r['passed'] for r in results))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats',type=int,default=3,choices=range(1,10))
    args=parser.parse_args()
    report=benchmark(args.repeats)
    print(json.dumps(report,indent=2,allow_nan=False))
    raise SystemExit(0 if report['passed'] else 1)

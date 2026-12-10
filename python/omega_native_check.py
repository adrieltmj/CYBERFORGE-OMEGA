"""Explicit bounded scientific Rust matrix verification, not SIMD certification."""
import argparse
import copy
import importlib
import json
import math
import statistics
import time

METHODS = ('matmul', 'matmul_lanes', 'matmul_compact')


def fixtures():
    cases = [('cancellation', [[1e16, 1., -1e16]], [[1., 2.], [1., 2.], [1., 2.]])]
    for m, k, n in ((1, 1, 1), (7, 13, 9), (64, 64, 64)):
        a = [[((i*17+j*7)%31-15)/13 for j in range(k)] for i in range(m)]
        b = [[((i*11+j*3)%29-14)/17 for j in range(n)] for i in range(k)]
        cases.append((f'{m}x{k}x{n}', a, b))
    return cases


def check_native(native, repeats=3):
    if type(repeats) is not int or not 1 <= repeats <= 5:
        raise ValueError('invalid repeat count')
    inputs = [(name, a, b, [[math.fsum(x*y for x,y in zip(row,col))
               for col in zip(*b)] for row in a]) for name,a,b in fixtures()]
    results = []
    for method in METHODS:
        fn = getattr(native, method, None)
        if not callable(fn):
            results.append({'method':method,'status':'unavailable'})
            continue
        cases = []
        for name,a,b,expected in inputs:
            try:
                def call():
                    left,right = copy.deepcopy(a),copy.deepcopy(b)
                    start = time.perf_counter_ns()
                    value = fn(left,right)
                    elapsed = (time.perf_counter_ns()-start)/1e6
                    if left != a or right != b:
                        raise ValueError('inputs changed')
                    if (not isinstance(value,list) or len(value)!=len(expected)
                            or any(not isinstance(row,list) or len(row)!=len(ref) for row,ref in zip(value,expected))
                            or any(type(x) not in (float,int) or not math.isfinite(x) for row in value for x in row)):
                        raise ValueError('invalid output')
                    error = max(abs(x-y) for row,ref in zip(value,expected) for x,y in zip(row,ref))
                    if not math.isfinite(error) or error > 1e-10:
                        raise ValueError('reference mismatch')
                    return elapsed,error
                warmup = call()  # validate and count error, exclude timing
                trials = [call() for _ in range(repeats)]
                cases.append({'fixture':name,'status':'verified',
                              'max_abs_error':max(warmup[1], *(e for _,e in trials)),
                              'median_ms':statistics.median(t for t,_ in trials)})
            except (ValueError,TypeError,ArithmeticError,RuntimeError,OSError) as exc:
                cases.append({'fixture':name,'status':'failed','error':type(exc).__name__})
        results.append({'method':method,'status':'verified' if all(c['status']=='verified' for c in cases) else 'failed','cases':cases})
    return {'schema':1,'repeats':repeats,'tolerance':1e-10,'results':results,
            'all_native_verified':all(r['status']=='verified' for r in results),
            'simd_instruction_verified':False,'timing_scope':'native_python_call_ms'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats',type=int,default=3,choices=range(1,6))
    args=parser.parse_args()
    try:
        native=importlib.import_module('omega_native')
    except (ImportError,OSError):
        native=None
    report=check_native(native,args.repeats)
    print(json.dumps(report,indent=2,allow_nan=False))
    return 0 if report['all_native_verified'] else 1 if any(r['status']=='failed' for r in report['results']) else 2


if __name__=='__main__':
    raise SystemExit(main())

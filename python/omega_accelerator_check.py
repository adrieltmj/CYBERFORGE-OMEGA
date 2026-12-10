"""Explicit local accelerator verification; no installation or network access."""
import importlib
import json
import math


def _optional(name):
    try:
        return importlib.import_module(name)
    except (ImportError, OSError):
        return None


def _check(name, calculate, a, b, expected):
    try:
        values = calculate(a, b)
        if (not isinstance(values, list) or len(values) != len(expected)
                or any(not isinstance(row, list) or len(row) != len(ref)
                       for row, ref in zip(values, expected))):
            raise ValueError('invalid result shape')
        if any(type(x) not in (int, float) or not math.isfinite(x)
               for row in values for x in row):
            raise ValueError('nonfinite or invalid result')
        error = max(abs(x-y) for row, ref in zip(values, expected) for x, y in zip(row, ref))
        return {'backend': name, 'status': 'verified' if error <= 1e-10 else 'failed',
                'max_abs_error': error}
    except (ValueError, TypeError, RuntimeError, OSError, ArithmeticError) as exc:
        return {'backend': name, 'status': 'failed', 'error': type(exc).__name__}


def verify():
    # Rectangular fixture with an odd inner dimension exercises the lane tail.
    a = [[(i*11+j*7)%19-9 for j in range(13)] for i in range(7)]
    b = [[((i*5+j*3)%17-8)/8 for j in range(9)] for i in range(13)]
    expected = [[math.fsum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
    native = _optional('omega_native')
    results = []
    for name, method in (('rust-native', 'matmul'), ('rust-lanes', 'matmul_lanes')):
        fn = getattr(native, method, None)
        results.append(_check(name, fn, a, b, expected) if callable(fn)
                       else {'backend': name, 'status': 'unavailable'})
    torch = _optional('torch')
    if torch is None:
        results.extend({'backend': name, 'status': 'unavailable'} for name in ('torch-cpu', 'cuda'))
    else:
        def calculate(device):
            def matmul(left, right):
                with torch.no_grad():
                    return (torch.tensor(left, dtype=torch.float64, device=device)
                            @ torch.tensor(right, dtype=torch.float64, device=device)).cpu().tolist()
            return matmul
        results.append(_check('torch-cpu', calculate('cpu'), a, b, expected))
        try:
            cuda = torch.cuda.is_available()
        except (RuntimeError, OSError):
            cuda = False
        results.append(_check('cuda', calculate('cuda'), a, b, expected) if cuda
                       else {'backend': 'cuda', 'status': 'unavailable'})
    return {'fixture': 'rectangular_7x13x9', 'tolerance': 1e-10, 'results': results,
            'simd_instruction_verified': False}


if __name__ == '__main__':
    report = verify()
    print(json.dumps(report, indent=2, allow_nan=False))
    raise SystemExit(1 if any(r['status'] == 'failed' for r in report['results']) else 0)

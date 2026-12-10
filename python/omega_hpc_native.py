"""Optional in-process Rust backend for bounded scientific matrices."""
import math


def native_module():
    try:
        import omega_native
    except (ImportError, OSError):
        return None
    return omega_native if callable(getattr(omega_native, 'matmul', None)) else None


def native_matmul(a, b):
    """Inputs are already validated by hpc_matmul; validate the returned shape."""
    native = native_module()
    if native is None:
        raise ValueError('Rust native backend unavailable')
    try:
        values = native.matmul(a, b)
    except (RuntimeError, TypeError, ArithmeticError) as exc:
        raise ValueError('Rust native computation failed') from exc
    if (not isinstance(values, list) or len(values) != len(a)
            or any(not isinstance(row, list) or len(row) != len(b[0]) for row in values)
            or any(type(x) not in (int, float) or not math.isfinite(x)
                   for row in values for x in row)):
        raise ValueError('invalid Rust native matrix result')
    return values

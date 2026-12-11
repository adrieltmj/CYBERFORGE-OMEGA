"""Bounded matrix computation with explicit, optional native Rust routing."""
import math
import os
from pathlib import Path
import subprocess


def _matrix(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 16:
        raise ValueError('invalid matrix rows')
    if not isinstance(rows[0], list) or not 1 <= len(rows[0]) <= 16:
        raise ValueError('invalid matrix columns')
    width = len(rows[0])
    if any(not isinstance(r, list) or len(r) != width for r in rows):
        raise ValueError('ragged matrix')
    if any(type(x) not in (int, float) or not -1e6 <= x <= 1e6 for r in rows for x in r):
        raise ValueError('invalid matrix value')
    return [[float(x) for x in r] for r in rows]


def native_path():
    name = 'cyberforge-omega.exe' if os.name == 'nt' else 'cyberforge-omega'
    return Path(__file__).resolve().parents[1] / 'target' / 'release' / name


def matrix_product(left, right, backend='python'):
    """Return a matrix and the actual backend; auto uses Rust only if present."""
    a, b = _matrix(left), _matrix(right)
    if backend not in ('python', 'rust', 'auto'):
        raise ValueError('invalid backend')
    if len(a[0]) != len(b) or len(a)*len(a[0])+len(b)*len(b[0]) > 256:
        raise ValueError('incompatible dimensions or input budget exceeded')
    columns = tuple(zip(*b))
    reference = [[math.fsum(x*y for x,y in zip(row,col)) for col in columns] for row in a]
    if backend == 'python':
        return {'backend':'python','values':reference}
    path = native_path()
    if not path.is_file() or not os.access(path, os.X_OK):
        if backend == 'auto':
            return {'backend':'python','values':reference}
        raise ValueError('native Rust executable unavailable')
    from omega_bridge import matmul
    try:
        result = matmul(a,b,executable=path)
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, ArithmeticError) as exc:
        raise ValueError('native matrix computation failed') from exc
    if len(result) != len(reference) or any(len(r)!=len(s) for r,s in zip(result,reference)):
        raise ValueError('native matrix shape mismatch')
    for row, expected, source in zip(result,reference,a):
        for actual, want, col in zip(row,expected,columns):
            scale = math.fsum(abs(x*y) for x,y in zip(source,col))
            if not math.isfinite(actual) or abs(actual-want)>1e-12*max(1.,scale):
                raise ValueError('native matrix verification failed')
    return {'backend':'rust','values':result}

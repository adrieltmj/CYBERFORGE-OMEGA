"""Optional tensor acceleration for bounded scientific matrix products."""
import math
from itertools import islice

MAX_DIM = 128
BACKENDS = ('auto', 'cpu', 'cuda', 'torch-cpu')


def _torch():
    try:
        import torch
    except ImportError:
        return None
    return torch


def capabilities():
    torch = _torch()
    return {'cpu': True, 'torch_cpu': torch is not None,
            'cuda': bool(torch is not None and torch.cuda.is_available()),
            'max_dimension': MAX_DIM}


def _matrix(values):
    rows = list(islice(iter(values), MAX_DIM + 1))
    if not 1 <= len(rows) <= MAX_DIM:
        raise ValueError('invalid matrix height')
    output = []
    for row in rows:
        data = list(islice(iter(row), MAX_DIM + 1))
        if not 1 <= len(data) <= MAX_DIM or (output and len(data) != len(output[0])):
            raise ValueError('invalid or ragged matrix')
        if any(type(x) not in (int, float) or abs(x) > 1e100 or not math.isfinite(x) for x in data):
            raise ValueError('matrix values must be finite and bounded')
        output.append([float(x) for x in data])
    return output


def matmul(left, right, backend='auto'):
    """Return a matrix product and the actual backend; auto falls back only on absence of CUDA."""
    if backend not in BACKENDS:
        raise ValueError('unknown backend')
    a, b = _matrix(left), _matrix(right)
    if len(a[0]) != len(b):
        raise ValueError('incompatible dimensions')
    torch = _torch() if backend != 'cpu' else None
    if backend == 'auto':
        backend = 'cuda' if torch is not None and torch.cuda.is_available() else 'cpu'
    if backend == 'cpu':
        columns = list(zip(*b))
        result = [[math.fsum(x*y for x,y in zip(row,col)) for col in columns] for row in a]
    else:
        if torch is None or (backend == 'cuda' and not torch.cuda.is_available()):
            raise RuntimeError('requested tensor backend unavailable')
        device = 'cuda' if backend == 'cuda' else 'cpu'
        with torch.no_grad():
            ta = torch.tensor(a, dtype=torch.float64, device=device)
            tb = torch.tensor(b, dtype=torch.float64, device=device)
            result = (ta @ tb).cpu().tolist()
    if any(not math.isfinite(x) for row in result for x in row):
        raise ValueError('nonfinite output')
    return {'backend': backend, 'dtype': 'float64', 'values': result}

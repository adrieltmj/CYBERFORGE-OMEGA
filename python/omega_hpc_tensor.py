"""Optional explicit PyTorch CPU/CUDA matrix backend for TITAN."""
import math


def _torch():
    try:
        import torch
    except (ImportError, OSError):
        return None
    return torch


def _cuda_available(torch):
    try:
        return bool(torch is not None and torch.cuda.is_available())
    except (RuntimeError, OSError):
        return False


def tensor_capabilities():
    torch = _torch()
    return {'torch-cpu': torch is not None,
            'cuda': _cuda_available(torch)}


def _check_tensor(value, device, dtype, shape):
    """Check actual tensor metadata before transferring output to the host."""
    if value.device != device or value.dtype != dtype or tuple(value.shape) != shape:
        raise ValueError('unexpected tensor device, dtype or shape')


def tensor_matmul(a, b, backend):
    """Validated HPC inputs; no silent fallback or automatic GPU allocation."""
    if backend not in ('torch-cpu', 'cuda'):
        raise ValueError('unknown tensor backend')
    torch = _torch()
    if torch is None or (backend == 'cuda' and not _cuda_available(torch)):
        raise ValueError('requested tensor backend unavailable')
    try:
        device = (torch.device('cuda', torch.cuda.current_device())
                  if backend == 'cuda' else torch.device('cpu'))
        with torch.no_grad():
            left = torch.tensor(a, dtype=torch.float64, device=device)
            right = torch.tensor(b, dtype=torch.float64, device=device)
            _check_tensor(left, device, torch.float64, (len(a), len(a[0])))
            _check_tensor(right, device, torch.float64, (len(b), len(b[0])))
            output = left @ right
            _check_tensor(output, device, torch.float64, (len(a), len(b[0])))
            values = output.cpu().tolist()
    except (RuntimeError, TypeError, ArithmeticError, OSError) as exc:
        raise ValueError('tensor computation failed') from exc
    if (not isinstance(values, list) or len(values) != len(a)
            or any(not isinstance(row, list) or len(row) != len(b[0]) for row in values)
            or any(type(x) not in (int, float) or not math.isfinite(x)
                   for row in values for x in row)):
        raise ValueError('invalid tensor matrix result')
    return values

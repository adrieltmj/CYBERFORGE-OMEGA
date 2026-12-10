"""Bounded row-major tensor permutation and single-axis contraction."""
import math
from itertools import product

MAX_ELEMENTS = 1024
MAX_WORK = 65536


def _shape(shape):
    if not isinstance(shape, list) or not 1 <= len(shape) <= 4:
        raise ValueError('invalid tensor rank')
    if any(type(n) is not int or not 1 <= n <= 128 for n in shape):
        raise ValueError('invalid tensor dimension')
    if math.prod(shape) > MAX_ELEMENTS:
        raise ValueError('tensor element budget exceeded')
    return tuple(shape)


def _tensor(shape, values):
    shape = _shape(shape)
    if not isinstance(values, list) or len(values) != math.prod(shape):
        raise ValueError('invalid tensor length')
    if any(type(x) not in (int, float) or not -1e6 <= x <= 1e6 for x in values):
        raise ValueError('invalid tensor value')
    return shape, [float(x) for x in values]


def _offset(index, shape):
    offset = 0
    for i, n in zip(index, shape):
        offset = offset * n + i
    return offset


def _indices(shape):
    return product(*(range(n) for n in shape))


def tensor_permute(shape, values, axes):
    shape, values = _tensor(shape, values)
    rank = len(shape)
    if not isinstance(axes, list) or len(axes) != rank or any(type(a) is not int for a in axes) or sorted(axes) != list(range(rank)):
        raise ValueError('invalid permutation')
    out_shape = tuple(shape[a] for a in axes)
    inverse = [axes.index(i) for i in range(rank)]
    out = [values[_offset([idx[p] for p in inverse], shape)] for idx in _indices(out_shape)]
    return {'shape': list(out_shape), 'values': out, 'layout': 'row-major'}


def tensor_contract(left_shape, left_values, right_shape, right_values, left_axis, right_axis):
    a, x = _tensor(left_shape, left_values)
    b, y = _tensor(right_shape, right_values)
    if type(left_axis) is not int or not 0 <= left_axis < len(a) or type(right_axis) is not int or not 0 <= right_axis < len(b):
        raise ValueError('invalid contraction axis')
    k = a[left_axis]
    if k != b[right_axis]:
        raise ValueError('incompatible contraction dimensions')
    ar = a[:left_axis] + a[left_axis+1:]
    br = b[:right_axis] + b[right_axis+1:]
    out_shape = ar + br
    count = math.prod(out_shape)
    if len(out_shape) > 4 or count > MAX_ELEMENTS or count*k > MAX_WORK:
        raise ValueError('contraction budget exceeded')
    out = []
    for idx in _indices(out_shape):
        ai, bi = idx[:len(ar)], idx[len(ar):]
        out.append(math.fsum(x[_offset(ai[:left_axis]+(j,)+ai[left_axis:], a)] * y[_offset(bi[:right_axis]+(j,)+bi[right_axis:], b)] for j in range(k)))
    return {'shape': list(out_shape), 'values': out, 'layout': 'row-major'}

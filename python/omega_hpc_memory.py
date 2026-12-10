"""Bounded column-block matrix products with an explicit packed payload budget."""
from array import array
import math


def _shape(matrix):
    if not isinstance(matrix, list) or not 1 <= len(matrix) <= 64:
        raise ValueError('invalid matrix height')
    if not isinstance(matrix[0], list) or not 1 <= len(matrix[0]) <= 64:
        raise ValueError('invalid matrix width')
    width = len(matrix[0])
    for row in matrix:
        if not isinstance(row, list) or len(row) != width:
            raise ValueError('ragged matrix')
        if any(type(x) not in (int, float) or not -1e6 <= x <= 1e6 for x in row):
            raise ValueError('invalid matrix value')
    return len(matrix), width


def blocked_matmul(left, right, workspace_bytes=1024):
    """Multiply bounded matrices with packed column blocks and compensated sums.

    The workspace budget limits packed float payload only, not Python objects,
    inputs, result storage or process RSS. Callers must not mutate inputs during
    execution. No native dependencies or external allocation are needed.
    """
    rows, inner = _shape(left)
    other, cols = _shape(right)
    if inner != other:
        raise ValueError('incompatible dimensions')
    if type(workspace_bytes) is not int or not 8 <= workspace_bytes <= 32768:
        raise ValueError('invalid workspace budget')
    item_bytes = array('d').itemsize
    column_bytes = inner * item_bytes
    block_cols = min(cols, workspace_bytes // column_bytes)
    if block_cols < 1:
        raise ValueError('workspace cannot hold one column')
    packed = array('d', [0.0]) * (inner * block_cols)
    values = [[0.0] * cols for _ in range(rows)]
    for start in range(0, cols, block_cols):
        width = min(block_cols, cols - start)
        for j in range(width):
            for k in range(inner):
                packed[j * inner + k] = right[k][start + j]
        for i, row in enumerate(left):
            for j in range(width):
                offset = j * inner
                values[i][start+j] = math.fsum(float(x) * packed[offset+k] for k,x in enumerate(row))
    return {'backend':'python-blocked', 'dtype':'float64', 'values':values,
            'block_columns':block_cols, 'packed_workspace_bytes':len(packed)*item_bytes,
            'workspace_limit_bytes':workspace_bytes}

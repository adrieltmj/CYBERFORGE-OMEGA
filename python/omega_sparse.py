"""Bounded canonical CSR encoding and matrix-vector multiplication."""
import math

MAX_DIM = 128
MAX_NNZ = 2048


def _dimension(n):
    if type(n) is not int or not 1 <= n <= MAX_DIM:
        raise ValueError('invalid sparse dimension')
    return n


def _number(x):
    if type(x) not in (int, float) or not -1e6 <= x <= 1e6:
        raise ValueError('invalid numeric value')
    return float(x)


def sparse_encode(matrix):
    """Encode dense data as canonical CSR; zero entries are omitted exactly."""
    if not isinstance(matrix, list):
        raise ValueError('invalid matrix')
    rows = _dimension(len(matrix))
    if not isinstance(matrix[0], list):
        raise ValueError('invalid row')
    cols = _dimension(len(matrix[0]))
    values, indices, indptr = [], [], [0]
    for row in matrix:
        if not isinstance(row, list) or len(row) != cols:
            raise ValueError('ragged matrix')
        for j, item in enumerate(row):
            x = _number(item)
            if x != 0:
                if len(values) == MAX_NNZ:
                    raise ValueError('nonzero budget exceeded')
                values.append(x)
                indices.append(j)
        indptr.append(len(values))
    nnz = len(values)
    return {'rows': rows, 'cols': cols, 'values': values, 'indices': indices,
            'indptr': indptr, 'nnz': nnz, 'density': nnz / (rows * cols),
            'dense_payload_bytes': 8 * rows * cols,
            'csr_payload_bytes': 12 * nnz + 4 * (rows + 1)}


def sparse_matvec(rows, cols, values, indices, indptr, vector):
    """Multiply canonical CSR by a vector without constructing a dense matrix."""
    rows, cols = _dimension(rows), _dimension(cols)
    if not all(isinstance(x, list) for x in (values, indices, indptr, vector)):
        raise ValueError('invalid sparse arrays')
    nnz = len(values)
    if nnz > min(MAX_NNZ, rows * cols) or len(indices) != nnz or len(indptr) != rows + 1 or len(vector) != cols:
        raise ValueError('invalid sparse lengths')
    if any(type(p) is not int or not 0 <= p <= nnz for p in indptr) or indptr[0] != 0 or indptr[-1] != nnz:
        raise ValueError('invalid row pointers')
    if any(a > b for a, b in zip(indptr, indptr[1:])):
        raise ValueError('unordered row pointers')
    if any(type(j) is not int or not 0 <= j < cols for j in indices):
        raise ValueError('invalid column indices')
    if any(_number(x) == 0 for x in values):
        raise ValueError('explicit zero in canonical CSR')
    v = [_number(x) for x in vector]
    for start, end in zip(indptr, indptr[1:]):
        if any(indices[k-1] >= indices[k] for k in range(start+1, end)):
            raise ValueError('unordered or duplicate column indices')
    result = [math.fsum(float(values[k]) * v[indices[k]] for k in range(start, end))
              for start, end in zip(indptr, indptr[1:])]
    return {'backend': 'python-csr', 'values': result, 'nnz': nnz}

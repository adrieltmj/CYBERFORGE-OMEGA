"""Static contracts for bounded local scientific matrix workloads."""

MAX_DIMENSION = 64
FLOAT64_BYTES = 8
CPU_AUTO_THRESHOLD = 4096
BACKENDS = ('python', 'numpy', 'rust-native', 'torch-cpu', 'cuda', 'auto')


def matrix_workload(rows, inner, columns, backend='auto'):
    """Describe logical scalar counts without allocating matrices or running solvers."""
    if any(type(n) is not int or not 1 <= n <= MAX_DIMENSION
           for n in (rows, inner, columns)):
        raise ValueError('invalid matrix dimensions')
    if not isinstance(backend, str) or backend not in BACKENDS:
        raise ValueError('unknown backend')
    a, b, result = rows * inner, inner * columns, rows * columns
    return {'schema': 1, 'rows': rows, 'inner': inner, 'columns': columns,
            'requested_backend': backend, 'dtype': 'float64',
            'scalar_products': rows * inner * columns,
            'left_payload_bytes': a * FLOAT64_BYTES,
            'right_payload_bytes': b * FLOAT64_BYTES,
            'result_payload_bytes': result * FLOAT64_BYTES,
            'logical_payload_bytes': (a + b + result) * FLOAT64_BYTES,
            'payload_scope': 'logical_float64_inputs_and_output_only',
            'gpu_opt_in': backend == 'cuda'}

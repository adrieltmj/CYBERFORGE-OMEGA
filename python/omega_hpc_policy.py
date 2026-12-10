"""Deterministic CPU routing policy; does not benchmark or guarantee speed."""


def select_cpu_backend(rows, inner, columns, numpy_available, native_available):
    """Choose by bounded workload size and installed backends, not live timing."""
    if rows * inner * columns < 4096:
        return 'python'
    if numpy_available:
        return 'numpy'
    if native_available:
        return 'rust-native'
    return 'python'

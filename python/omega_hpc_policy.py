"""Deterministic CPU routing policy; does not benchmark or guarantee speed."""

from omega_hpc_contract import CPU_AUTO_THRESHOLD


def select_cpu_backend(rows, inner, columns, numpy_available, native_available):
    """Choose by bounded workload size and installed backends, not live timing."""
    if rows * inner * columns < CPU_AUTO_THRESHOLD:
        return 'python'
    if numpy_available:
        return 'numpy'
    if native_available:
        return 'rust-native'
    return 'python'

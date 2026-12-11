# TITAN 0.92.1 — bounded scientific matrix workload architecture

Base: 78310ef1d93a6541f16436688d789bc4f00a1e5b.

## Changes

The existing matrix path validates up to 64 rows/inner/columns and supports explicit python, numpy, rust-native, torch-cpu, cuda, plus opt-in auto CPU. The new pure matrix workload contract centralizes dimensions, backend identifiers, float64 logical payload and scalar product count. preview_matmul uses the same selection path as hpc_matmul. Auto retains the existing threshold of 4096 scalar products and priority NumPy, then native Rust, then Python; smaller work does not probe optional packages. Explicit selection is never silently replaced. Explicit CUDA preview does not allocate tensors or claim availability. An auto package probe is not proof of execution, SIMD or acceleration. The legacy matrix result shape remains unchanged.

Examples (from repository root):
- PYTHONPATH=python python -c "from omega_hpc import preview_matmul; print(preview_matmul(64,64,64))"
- PYTHONPATH=python python -c "from omega_hpc_contract import matrix_workload; print(matrix_workload(64,64,64,'cuda'))"

For a 64x64 square product, the formula gives 262144 scalar products and 98304 logical bytes for two float64 inputs and one output. These are analytical counts, not measured CPU time, peak RAM, VRAM or transfer size. Python object allocations, backend workspaces and library allocations are excluded. No increased matrix cap, new runtime loading, new network feature, new scientific operation or hardware support claim.

Seven regression tests written. No tests, compilation or CI dispatch performed per user instruction. The 0.91.10 candidate still requires acceptance validation. New source file paths checked against the parent tree before writing. Source readback and publication only.

Next: 0.92.2 bounded native Rust numerical optimization and independent benchmarks.

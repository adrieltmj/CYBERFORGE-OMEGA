# TITAN EXTREME — sparse computing

The catalogue grows from 23 to 25 registered plan operations without removing earlier solvers.

- sparse_matvec: compressed sparse row (CSR), zero-based row offsets and sorted unique column indices, at most 2,048 rows and columns and 8,192 stored entries. Empty rows and all-zero matrices are valid. Complexity is O(nnz + rows), with no dense matrix allocation.
- sparse_cg: Jacobi preconditioned conjugate gradient for real, exactly symmetric, strictly diagonally dominant matrices with positive diagonal. This is a conservative sufficient SPD condition, not support for every SPD or arbitrary sparse matrix. Up to 2,048 unknowns, 256 iterations, with the additional work bound iterations * (2*nnz + 8*n) <= 2,000,000. True residual is recomputed each iteration, and nonconvergence is reported explicitly. No accuracy claim beyond the reported residual; ill-conditioned systems can still have solution error.
- matrix_product_parallel: full compensated Python cross-check remains the default. Optional verification='projected' performs three deterministic signed projections and five corner/center spot checks instead of a complete reference multiplication. This is numerical screening, not a proof, and can miss errors. The report names the actual policy; no speedup is asserted before benchmarks.

For a 2,048-square matrix with 8,192 stored entries, dense float64 values alone use 33,554,432 bytes; conceptual CSR arrays (float64 values, int32 indices and offsets) use 106,500 bytes, approximately 315x less. This is a theoretical array representation comparison, not actual Python process memory or a measured improvement.

The 64 KiB plan/report budget, 128-value inter-block vector transfers and 16x16 transfer matrix bounds remain unchanged. Large sparse examples are therefore direct Python-kernel limits, not unconditional HTTP-plan capacity. A future bulk-data route is required for larger datasets. The current implementation is CPU/Python sparse computation; native sparse kernels, GPU and multi-node computation are future work.

Tests have been written but not executed. No build or benchmark has been triggered. Final compilation remains reserved for the final validation branch.

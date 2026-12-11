# COSMOS 0.95.9 — explicit CPU/GPU simulation backend

Base: 4287dd5e3d52db89730b1cf08124217b973a95c5.

Adds heat_batch_backend: 1–4 same-shape 3–16 by 3–16 grids, 256
steps maximum, existing fixed-boundary 2D heat stencil with ratio
<=0.25. Explicit Python CPU, optional PyTorch CPU and CUDA Float64
backends; batched tensor slices on the selected device, no fallback.
All runs checked against the existing Python heat_grid reference,
with scale-relative tolerance, exact boundary preservation and
initial-range overshoot checks. Python backend comparison is a repeat
of the same implementation, not an independent analytic check.
Estimated numeric payload policy and CUDA free-memory snapshot
before allocations; not a peak memory cap. Optional warmup and up
to three timed repetitions, median latency and interior updates/s
include transfers but exclude reference computation and comparison.
No guaranteed speedup, distributed compute or generalized GPU
support for other solvers. Seven tests authored (including optional
hardware tests), not executed. 87 total operations, 24 COSMOS,
24 admission credits. Studio candidate 0.95.9.
Compilation deferred. Next: scientific acceptance preparation.

# PROMETHEUS 0.94.8 — prepared batch inference

Base: 31e58a1896fb3d1f814a7251da9b3b0bb47d7dc1.

Adds dense_inference: verified existing dense Float64 or packed INT8 artifact;
INT8 is reconstructed to Float64. Prepares immutable Python weight columns
or optional PyTorch Float64 tensors once per call. Explicit python_cpu,
torch-cpu, cuda, no fallback. Up to 64 rows and batch size 64, 1–5 repeats
plus warmup. Validates probabilities and compares against the existing
CPU reference for the same reconstructed model (1e-9 absolute tolerance).
Opt-in preparation and median batch-run latency, throughput; timing excludes
reference and output comparisons but includes conversion and host transfer.
CUDA memory snapshot and estimated payload policy (1 MiB maximum), not
peak memory guarantee. No persistent cache, native integer kernels or
measured speedup. Existing registry format remains unchanged; exported
model objects can be passed directly to the workbench operation. No
automatic deployment or external compute. Six tests authored, no execution
or compilation. 68 overall operations, 17 PROMETHEUS, 16 policy credits.
Studio candidate 0.94.8; other versions unchanged.
Next: evaluation and explainability.

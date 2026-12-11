# TITAN GPU EXTREME COMPUTING

Adds the 40th scientific operation, gpu_matmul, and two explicit GPU services. The optional local PyTorch runtime is imported lazily only on a GPU probe or GPU/auto request. No dependency installation, remote compute, automatic hardware activation or network transfer is performed by OMEGA. CPU-only installations keep working. A suitable PyTorch distribution, supported driver and hardware must already be installed by the operator; CUDA and ROCm devices exposed through torch.cuda are candidates. MPS, Vulkan, mobile GPU APIs and simultaneous multi-GPU execution are not implemented.

## Scientific operation
gpu_matmul uses float64 and checks all output cells against compensated CPU sums. Default backend is cpu. Explicit gpu fails if unsupported; auto falls back only when the runtime is unavailable, not when a GPU calculation or admission fails. Existing report constraints apply: at most 128 per dimension, 2048 input elements, 1024 output elements. Because of full CPU verification, no net acceleration is promised for this operation.

## Device management
GET /api/gpu lists up to eight visible devices, name, reported total/free memory and device capability, or an explicit unavailable state. Selection is per request. The memory admission policy allows 1–256 MiB of estimated tensor allocation and reserves 32 MiB of reported free device memory. These are conservative admission estimates, not a hard VRAM quota; framework context, allocator caches, workspaces and concurrent external processes may require more. Runtime errors are not treated as successful GPU execution.

## Benchmark
POST /api/gpu/benchmark accepts size, repeats, device and memory_mib. A synthetic FP64 GEMM of square size 32–1024 is warmed up once, timed for 1–5 synchronized repetitions, and checked cell-by-cell against a closed-form integer product. Host verification and data transfers are excluded from timing. The result reports elapsed seconds and nominal GFLOP/s calculated using 2*n^3 divided by median time. It is not an end-to-end application benchmark, a hardware peak rating, or a comparison with CPU. Benchmark results are returned directly, not stored in the existing CPU benchmark history.

STUDIO includes explicit detection and benchmark controls. GPU operations remain serial barriers in ATLAS; no GPU training or distributed job scheduling is added. Android's CPU operation remains available; Android GPU acceleration is not supported by this increment. Prepared tests cover missing runtime, limits, CPU operation, report integration and conditional real-device parity. No tests, benchmarks, training jobs or compilation have been executed. V59 remains the final validation gate.

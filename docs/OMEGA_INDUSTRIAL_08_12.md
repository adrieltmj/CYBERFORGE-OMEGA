# Industrial milestones 08–12 / 60 — hybrid CPU/GPU foundation

Provisional numbering after 03–07; original full register unavailable.

| Milestone | Implemented increment |
|---|---|
| 08 GPU MEMORY ADMISSION | Shared exact-size FP64 input/output tensor estimate, validated user budget and observed free memory with a 32 MiB reserve; used by existing GPU admission |
| 09 GPU DEVICE INTELLIGENCE | Deterministic recommendation among observed devices by free memory, stable tie break, explicit diagnostic POST /api/gpu/preview |
| 10 GPU RESOURCE ISOLATION | Nonblocking per-device process-local lock around GPU matrix multiplication and synthetic benchmark, released on success or exception |
| 11 GPU PROTECTED BENCHMARK | Local server benchmark endpoint rechecks existing automatic thermal, energy and memory admission before dispatch |
| 12 HYBRID NATIVE CPU | Existing native matrix path caps actual worker argument by visible CPU quota/affinity and row count; keeps scientific verification and report schema |

GPU preview validates dimensions and memory before probing optional PyTorch. It performs no scientific computation; runtime probing may initialize a device context. Recommendation is not a reservation and never automatically switches the execution backend or device. CPU-only execution still requires no PyTorch. GPU memory estimates exclude allocator overhead, caches and other processes. Locks are local to one Python process and do not enforce OS-level exclusivity. The benchmark protection is admission-only, not active interruption; direct Python GPU calls and legacy scientific operation routes still retain earlier contracts. GPU support is existing CUDA/ROCm through PyTorch only; no Metal, Vulkan or Android GPU driver integration. FP64 and existing full numeric checks remain intact. Six regression cases prepared; no compilation, tests or benchmarks executed. Final validation reserved for milestone 60.

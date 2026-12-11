# TITAN 0.92.6 — scientific GPU verification

Base: 4235ef5ba71d8c7e456b8e043bd245e7a7b66466.

The optional PyTorch tensor path resolves CUDA to the current explicit device index and checks actual input/output tensor device, Float64 dtype and shapes before copying the output to CPU. Existing matrix result schema, automatic CPU selection, dimension cap 64, finite-value checks and no-silent-fallback behavior are preserved. The CUDA diagnostic records device index, name, compute capability and total/free memory, rejects invalid memory snapshots or an observed current-device change around a trial. The logical payload estimate (96 KiB maximum) is not a peak allocation limit. Memory availability can change immediately. CPU reports keep CUDA-only fields null.

Six tests authored: three diagnostic and three tensor metadata/dispatch tests. Existing memory and actual-CUDA tests adapted. Fake GPU tests are software contract tests, not device evidence. Later commands:
- python python/omega_gpu_check.py --backend torch-cpu --size 64 --repeats 5
- python python/omega_gpu_check.py --backend cuda --size 64 --repeats 5

Existing independent fsum reference, tolerance 1e-10, warmup and timed trials, and diagnostic exit codes remain. No new dependencies, GPU rental, remote execution or automatic GPU allocation. Optional PyTorch must already be installed. No actual CUDA performance, Vulkan, Metal or Android GPU support demonstrated. Tests, compilation and CI dispatch deferred at user request. Static source publication and readback only. Studio 0.92.6; Rust, native and report versions unchanged. Next: adaptive bounded scientific parallelism.

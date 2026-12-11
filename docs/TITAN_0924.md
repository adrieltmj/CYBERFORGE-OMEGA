# TITAN 0.92.4 — ARM64-oriented scientific path

Base: 4dd61437baa85159b4acb4b974237f6164e1796c.

Adds an opt-in ARM64 profile for scientific vector and dense matrix products. It selects a two-product software staging width only when the binary targets AArch64, runtime NEON detection succeeds, and the compile target enables NEON. All other targets use an explicitly reported scalar route. The width reflects two Float64 values, not proof of a 128-bit hardware instruction. No explicit SIMD intrinsic, unsafe code, target-feature override, or automatic global backend change. Public dot validation, ordered Neumaier summation, checked intermediates and matrix dimension caps are preserved. Matrix::multiply_arm64 returns the software route together with the result; default multiply and Python binding APIs remain unchanged.

Four regression tests authored: all eight synthetic policy combinations, actual vector route numeric/error parity, detected architecture consistency and matrix result/error parity. The benchmark uses bounded 31/64/128 square integer-valued fixtures, exact integer reference checks, warmup, five interleaved full matrix calls per route per size. It reports runtime and compile-time NEON indicators separately and the selected software path. On non-ARM64 the preferred route is scalar, so the comparison is not an ARM64 performance measurement.

Later Termux campaign, from the repository root:
- cargo run --release --example simd_capabilities
- cargo run --release --example arm64_science_benchmark

Actual NEON machine-code generation and execution, thermal effects, and acceleration remain unverified. Rust candidate 0.66.3; Studio candidate 0.92.4. No new dependencies, no compilation, test execution or CI dispatch per user instruction. Static content readback only. Next: x86 AVX/AVX2 scientific path preparation.

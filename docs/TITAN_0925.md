# TITAN 0.92.5 — x86 AVX-oriented scientific path

Base: e301b0a09fc7b1a02f84cd78d28cd8d5a23ecb8a.

Introduces opt-in x86/x86_64 scientific routing for compensated Float64 vector and matrix products. Runtime detection and compile-time availability of AVX and AVX2 are reported independently. The four-product software staging candidate requires x86, runtime AVX and compile-target AVX. AVX2 is diagnostic metadata only; both use the same software width. No extra AVX2 floating-point speed tier is claimed. All other profiles choose the scalar path. This is a routing policy, not a guarantee that a binary globally compiled with AVX can run on a CPU lacking AVX.

No explicit AVX instructions, unsafe code, target-feature forcing, new dependency, changed default multiplication path, or changed Python API. Existing matrix bounds and compensated reduction remain. Four Rust tests authored: all 32 synthetic policy combinations, public vector numerical/error contract, real architecture profile consistency and matrix parity.

Benchmark: cargo run --release --example x86_science_benchmark. It checks 31, 64 and 128 square integer-valued matrix fixtures against independent exact integer sums, then compares five interleaved calls per route per size. Reports actual software route; on generic binaries without compile-target AVX the preferred path remains scalar. No forced compiler flags are added. Machine-code evidence and hardware performance measurements are still required; a four-value block is not proof of a 256-bit instruction.

Studio source candidate 0.92.5, Rust core 0.66.4; native binding/report versions unchanged. No tests, compilation or CI dispatch per user instruction. Static path collision check and exact source readback only. Next: explicit bounded scientific GPU backend verification.

# TITAN 0.92.3 — portable staged vector engine

Base: 7e7bb79c2c63019ef861445d8458d584d6778a21.

Adds a typed software staging width (2/4/8) to the bounded Rust dot product. The historical dot_lanes API still chooses four. All staged variants preserve the existing ordered Neumaier reduction, validate public input slices and reject non-finite arithmetic. Matrix::multiply_lanes now reuses the immutable validated matrix invariant, as the default/compact paths do. No unsafe code, new dependency, runtime target-feature enabling, relaxed arithmetic, or forced SIMD instruction. The scalar default path is unchanged.

Three regression tests authored: exact independent integer sums for lengths 1..129, cancellation/overflow/invalid values across widths, and staged matrix cancellation/overflow. Existing tests retained. New vector_lanes_benchmark compares scalar and 2/4/8 staging for lengths 127, 4096 and 65537, with a checked warmup, independent exact integer reference, rotating timing order and five samples each. Timings include public input validation. Run later: cargo run --release --example vector_lanes_benchmark.

Software staging width does not establish machine SIMD register width or actual instruction execution. ARM64 NEON and x86 AVX/AVX2 verification require compilation, inspection of generated machine code and measurements on the relevant hardware. No benchmark or speedup claim at this stage. Rust source candidate 0.66.2, Studio 0.92.3; native package and report schema unchanged. Compilation, tests and CI deferred per user request. Static readback only. Next: ARM64 scientific kernel validation preparation.

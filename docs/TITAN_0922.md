# TITAN 0.92.2 — native validated matrix kernel

Base: 36231488a703513010531b6634dc17e807fdd3d5.

The existing Matrix constructor validates all values and dimensions, its fields are private, and accessors are immutable. Transposition and compact column copying preserve these invariants. The default, compact and parallel matrix products previously repeated input finiteness scans at every dot product. A crate-private dot_prevalidated kernel now reuses the established matrix invariant. Public dot still validates external slices; both paths use identical ordered Neumaier accumulation and check all arithmetic intermediates. Length, empty and size checks remain in the internal kernel. No unsafe code, relaxed arithmetic or explicit SIMD. The experimental lane path is unchanged.

At 128x128, the source-level analytical count of removed redundant input finiteness tests is 2 * 128^3 = 4,194,304 per product (excluding initial matrix validation and output validation). This is not a measured speedup; compiler behavior, branch costs and memory effects are unmeasured.

Two new Rust regression tests cover rectangular, cancellation-preserving reference parity and numeric overflow. Existing cancellation tests remain. The new matrix_validated_benchmark compares five interleaved measurements for each of 16, 64 and 128 square sizes with the original public-dot loop, and checks the bounded integer fixture against an independent integer sum. Timing includes transpose/output allocation but excludes reference checks. Run later: cargo run --release --example matrix_validated_benchmark.

Rust core candidate version advanced to 0.66.1; workspace experiment package and Python binding API version unchanged. No lockfile tracked. No changes to Python matrix limits or result schema. No compilation, test execution or CI dispatch at user request; Rust syntax, Clippy and actual performance remain unvalidated. Next: safe SIMD-oriented numerical path development and measured verification later.

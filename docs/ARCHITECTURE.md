# OMEGA 0.9 — Rust foundation

The public Rust kernel starts with bounded numerical operations: descriptive statistics, compensated dot products and trapezoidal integration. The CLI exposes statistics as JSON. No external crates or unsafe Rust are used.

## Status
The Python 0.8 archive remains separate for now; the full Python migration, native bindings, GPU computing and GUI are future work. Tests are supplied, with CI intended to verify the Rust toolchain. No performance claim is made before measurement.

## Run
- cargo test --all-targets
- cargo run -- stats 1 2 3 4

The research scope is scientific computing and defensive research using synthetic data. The software does not implement real-world attack execution.

## 0.10 matrix engine
Dense row-major matrices up to 128 by 128. Addition, transpose, identity and compensated multiplication. The CLI and Python adapter allow a combined 256 input scalars per matrix multiplication. No native Python extension yet. The 0.8 archive remains separate. No benchmark speedup is claimed.

# CYBERFORGE OMEGA

Open scientific computing and intelligent software research ecosystem. Apache-2.0.

## 0.13 modular scientific foundation

- Rust library: descriptive statistics, compensated dot product and trapezoidal integration.
- Rust CLI: JSON statistics for finite numerical samples.
- Python adapter: invokes the local release executable for statistics.
- Matrix addition, transpose, identity and multiplication with compensated accumulation.
- Native radix-2 FFT/inverse FFT, scaled-pivot linear solver and Cholesky factorization.
- Bounded parallel matrix multiplication and ordered batch descriptive statistics.
- Historical Python science module (statistics, Monte Carlo, regression, bootstrap, DFT and integration).
- Cargo workspace with a separate typed scientific experiment runner (32 experiments, 200,000 input values per plan).
- 64 Rust tests, 11 Python adapter tests and 10 migrated science tests; CI configured for Linux, Windows and macOS.

## Quick start

```sh
cargo test --workspace --all-targets
cargo run -p omega-experiment --example research
cargo build --release
cargo run --release --example signal_benchmark
cargo run --release --example parallel_benchmark
cargo run -- stats 1 2 3 4
cargo run -- matmul 1 2 1 2 3 4 5
python -m unittest discover -s python -p "test_*.py"
```

The Python 0.8 research prototype is partially imported (science module only); other modules and the historical test suite remain separate. Native Python bindings, GPU support, agent integration and graphical interfaces are planned, not implemented here. CI outcomes should be checked in the Actions tab.

Research and cybersecurity experiments are limited to defensive analysis and synthetic simulations.

See [architecture](docs/ARCHITECTURE.md) and [license](LICENSE).

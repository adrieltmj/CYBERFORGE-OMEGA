# CYBERFORGE OMEGA

Open scientific computing and intelligent software research ecosystem. Apache-2.0.

## 0.15 scientific memory

- Rust library: descriptive statistics, compensated dot product and trapezoidal integration.
- Rust CLI: JSON statistics for finite numerical samples.
- Python adapter: invokes the local release executable for statistics.
- Matrix addition, transpose, identity and multiplication with compensated accumulation.
- Native radix-2 FFT/inverse FFT, scaled-pivot linear solver and Cholesky factorization.
- Bounded parallel matrix multiplication and ordered batch descriptive statistics.
- Historical Python science module (statistics, Monte Carlo, regression, bootstrap, DFT and integration).
- Cargo workspace with a separate typed scientific experiment runner (32 experiments, 200,000 input values per plan).
- Local SQLite experiment history, versioned result cache, SHA-256 consistency checks and bounded retention.
- 64 Rust tests, 11 Python adapter tests and 10 migrated science tests and 16 scientific memory tests; CI configured for Linux, Windows and macOS.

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

The Python 0.8 research prototype is partially imported (science module only); other modules and the historical test suite remain separate. An optional PyO3 native extension is provided separately (unvalidated until built). The regular Rust CLI and JSON adapter remain available. GPU support, agent integration and graphical interfaces are still planned. CI outcomes should be checked in the Actions tab.

Research and cybersecurity experiments are limited to defensive analysis and synthetic simulations.

See [architecture](docs/ARCHITECTURE.md) and [license](LICENSE).

## Optional native Python module (desktop CPython)

From the repository root, activate a Python virtual environment, then run:

```sh
python -m pip install ./bindings/python
python -m unittest discover -s bindings/python/tests -v
```

Example: `python -c "import omega_native as o; print(o.summarize([1,2,3]))"`.
The extension is separate from the default Cargo workspace to preserve the dependency-free Rust CLI, including on Termux. Native Android support has not been validated. GitHub Actions is manual only: choose quick for Rust tests or release for full validation.

## Scientific memory (Python standard library)

From the repository root:

```sh
PYTHONPATH=python python -c "from scientific_memory import ScientificMemory; m=ScientificMemory('omega_memory.sqlite'); print(m.run('describe', values=[10,20,30])); print(m.run('describe', values=[10,20,30]))"
python -m unittest discover -s python -p "test_scientific_memory.py" -v
```

Local database files contain input data and results. Do not publish sensitive data. SHA-256 checks detect accidental corruption, not a malicious writer who can recompute hashes. History retains up to 256 records and the cache is version-specific. The native extension remains at 0.14.0 until a separate native release.

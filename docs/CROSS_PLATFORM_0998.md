# OMEGA 0.99.8 — cross-platform workstream

This branch extends the accessible 0.66 baseline with the 0.99.6 and 0.99.7 isolated changes. It is not a complete industrial release.

The Python bridge and matrix adapter now share a fixed repository-relative native binary resolver, use the .exe suffix on Windows, and explicitly decode Rust JSON subprocess output as UTF-8. The command remains an argument list with no shell, a ten-second timeout, fixed sample limits and existing numerical verification. No PATH-based executable discovery, new dependencies or cross-compiled binaries were introduced.

## Release test matrix

| Target | Required evidence |
| --- | --- |
| Windows x86-64 | native Rust build and tests; Python suite, CLI paths containing spaces |
| Linux x86-64 | native Rust build and tests; Python suite and CLI smoke |
| macOS ARM64 and x86-64 | native Rust build and tests on each actual architecture; Python suite |
| Linux ARM64 | native Rust build and tests; Python suite |
| Android ARM64 / Termux | build from source inside Termux; Python suite and CLI smoke; local browser test |

Run in the checkout root on each target, using Python 3 (substitute python3 or py -3 if necessary):

```sh
cargo test --workspace --all-targets
cargo build --release
python -m unittest discover -s python -p "test_*.py" -v
cargo run --release -- stats 1 2 3
```

On Termux, install the required tools in the Termux environment (`pkg install rust python git`), keep the working tree under the private home directory rather than shared storage, then run the same checks. The optional desktop Python extension, Android APK, iOS, GPU and actual browser integration require separate validation. No claim that native Android or every CPU architecture works yet.

Five new adapter tests exercise platform filename rules, shared absolute paths, explicit UTF-8, paths with spaces and malformed responses using mocks. Mocks are not physical platform tests. Record the OS, architecture, Rust and Python versions, exit status, failing test names and artifact hashes for each real target. Do not mark an unexecuted target as passed. No CI dispatch in this increment.

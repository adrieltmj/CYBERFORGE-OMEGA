# Scientific system validation — 0.90.9 candidate

## Executed local regression

Base commit: bfba74324b880ce3487812f9772392613570400a. Linux x86_64, Python 3.13.5. A subset of 68 local Python files (34 source/support files and 34 test modules) was assembled from previous local scientific test workspaces; every Git blob SHA-1 matched the corresponding path in the base GitHub tree before execution. Command in the isolated directory: python -m unittest discover -v.

- 237 tests collected; 234 passed; 0 failures or errors; 3 skipped. Elapsed 1.373 seconds.
- Skips: GPUCheckTests.test_real_cuda, TensorHPCTests.test_real_cuda, NativeHPCTests.test_real_extension.
- 34 of 82 repository Python test modules available in the local subset; 48 not run. The full repository is not mounted in this environment.
- This regression does not execute the complete server, catalogue, historical storage, native Rust build or all learning engines.

## Release gate changes

The manual release workflow now explicitly runs all three Studio Node test files on Linux, Windows and macOS, in addition to the previously configured Rust compilation/tests, Python suite and optional Linux native binding checks. No workflow was dispatched. The added workflow command has not been exercised on the CI runners. No change to scientific operation registry or calculation paths.

## Remaining release gates

- Full 82-module Python suite and real 47-operation catalogue smoke check.
- Rust compiler, native binding, actual SIMD inspection and CUDA hardware.
- Browser DOM and Android/NEXORA end-to-end checks.
- Full SQLite backup/recovery integration and historical compatibility.
- Distribution build and verification.

The version is a development candidate, not a certified release; main and native package version unchanged.

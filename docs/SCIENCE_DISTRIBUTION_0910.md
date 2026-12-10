# Scientific source candidate — 0.90.10

This increment prepares release metadata and documentation, not a certified distribution. The Studio candidate, Rust package, optional native binding and persisted report format are separately versioned. Do not infer that changing the Studio label upgrades a binary or migrates stored reports.

| Component | Declared version |
|---|---|
| Studio | 0.90.10 |
| Rust package | 0.66.0 |
| Optional PyO3 package | 0.14.0 |
| Workbench report schema | 0.47.0 |

The read-only checker (Python 3.11+; CI baseline 3.12) compares the declared metadata with the source literals and TOML manifests without importing the application. Run `python python/omega_release_check.py` in the source root. A matching result does not verify a built binary, artifact contents, authenticity, safety, migration or installation. Update the manifest when changing a component version. The manual release workflow includes this gate.

Local isolated regression: seven tests passed in 0.010 s on Python 3.13.5. Source and test blob hashes compared to locally tested files before publishing the branch. Actual full-checkout invocation and CI not executed here.

Previous regression: 234 passed, three skipped, zero failures among 237 collected in a 34-module subset at the 0.90.8 base. See SCIENCE_VALIDATION_0909.md. This is historical evidence, not a rerun of the 0.90.10 candidate.

## Before a certified distribution

Complete the remaining Python suites, all catalogue examples, storage recovery, native build, hardware validation where claimed, browser and platform tests. Resolve failures, verify clean installation and upgrade, document exact artifact hashes and verify the actual distribution. No APK, wheel, installer, ZIP or official release was produced or published by this increment. Main and package versions unchanged. No remote CI dispatched.

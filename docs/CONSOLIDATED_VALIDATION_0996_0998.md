# Consolidated 0.99.6–0.99.8 workstream

The visible repository baseline is 0.66, not an independently verified 0.99.5 release. This branch is cumulative and main remains unchanged.

- COSMOS: reusable double heat buffer and triple wave buffer; fixed boundaries and arithmetic retained. Four targeted tests passed in a local copy of the exact solver and reproduced _values dependency (75 heat and 60 wave comparisons against previous loops, plus modal and equilibrium cases). Git blob hashes match the locally tested solver and new test.
- Corrected the earlier damped oscillator sampling test to use 302 rather than 301 steps, so the extra final sample is actually exercised. Full original suite still needs execution.
- TITAN: prior matrix column reuse and single-worker batch changes retained. No full application performance or GPU/power claims.
- Portability: local validation script and four unit tests of its gate behavior, all passed in a local copy; source/test blob hashes match. It runs Rust tests/build, CLI and Python bridge checks, Python tests and its own tests. Missing tools or failing steps prevent a full pass. A first Cargo test may generate a missing lockfile; subsequent build requires it.
- The validation script is not a CI dispatch or a certification. Local full checkout and Rust toolchain were unavailable in this session.

Run in checkout root on each supported target:

    python tools/validate_platform.py --report validation-report.json

Use python3 or py -3 if needed. Choose a new report filename for each run; existing reports are not overwritten. The --python-only option performs partial validation and cannot mark the native gate passed. Review the report, skipped tests and actual platform before release; retain build evidence and reconcile with the intended industrial version. Android/Termux, Windows, Linux ARM64, macOS, GPU and native desktop extension remain separately unverified.

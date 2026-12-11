# OMEGA 0.99.9 — industrial integration workstream

Cumulative branch from 0.99.8, based on the accessible 0.66 main. No release tag or main merge.

New integration suite tests an eight-operation scientific plan (CORE, NEWTON, COSMOS, TITAN) including scalar/vector/matrix exchanges, exact and analytic references, deterministic report hashes, failure isolation and resource budget admission. Four integration test methods are present but have not been executed against the full checkout.

Build validator now uses Cargo offline, the fixed repository target directory, workspace tests and a locked release build. If no lockfile exists, initial Cargo tests may generate it. It retains real CLI and bridge smoke tests, full Python discovery, validator unit tests and SHA-256 output. Optional bindings and GPU remain outside this scope.

Evidence: five validator unit tests passed locally in 0.006 s, using mocked build calls; source and test Git blob hashes match the exact tested copies (01876029d9c2ff773bf861fbb7c5e8d6790a676e and b65908b0ae05e7f5fad050e0472df834e9e75bbe). This session had no Cargo/Rust compiler and repository cloning failed because GitHub DNS could not resolve in the terminal. No native binary or full integration success is claimed. No CI dispatch.

On a checkout of this branch, run:
    python tools/validate_platform.py --report validation-0999.json

Use python3 if needed. Inspect all statuses, skipped tests and artifact identity. The report file must not already exist. Require actual native builds and integration tests on supported target devices before the final 0.99.10 decision. The current package manifest remains version 0.66.0; the 0.99.x labels name validation workstreams, not published binary versions.

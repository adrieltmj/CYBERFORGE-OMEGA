# Final industrial release gate — 0.99.10 workstream

The cumulative candidate starts from the accessible 0.66.0 package. The 0.99.x workstream names are not published package versions. Main and existing tags remain unchanged.

The validator builds all Rust workspace members, executes the full Rust/Python test commands and captures tracked Git source identity before and after validation. The separate release gate checks the six required step records, successful exit statuses, clean tracked revision, and the actual binary size and SHA-256. Nine release-gate unit tests passed locally against fixtures (not a compiled binary). The Git blob hashes of the tested copies were 33e148c63bfb49a6bb04f4f9c245c7a1f22f7411 and 6275d0b76834551ea10c8a9f5accb5e03784ea9a. These checks detect inconsistency, not malicious fabrication of unsigned reports. Use an isolated clean checkout; untracked inputs are not verified.

From the candidate checkout, run:
    python -m unittest discover -s tools -p "test_*.py" -v
    python tools/validate_platform.py --report validation-final.json

Then run the gate using the full Git commit SHA:
    python tools/release_gate.py validation-final.json target/release/cyberforge-omega --commit FULL_COMMIT_SHA

On Windows, use cyberforge-omega.exe. Record actual toolchain, platform and architecture for each run. A passing gate applies only to the observed local native workspace and Python tests, not to GPU, APK, iOS, optional bindings, scientific certification, all devices or prior unretrieved workstreams.

Compilation in the assistant terminal is blocked: Cargo and rustc are absent, and GitHub cloning fails with DNS resolution errors. Native build success must be established on a real runner. Do not publish a release or merge the candidate solely based on these unit tests. Require desktop and Termux evidence and resolve remaining scope gaps before claiming industrial maturity.

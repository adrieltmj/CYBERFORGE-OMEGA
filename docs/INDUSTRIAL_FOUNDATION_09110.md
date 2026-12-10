# Industrial foundation 0.91.10 — source candidate acceptance preparation

Base: 9014f5634f4e04f548f9409d23baee6649699b47.

## Source audit

The 0.91.9 tree contains 177 Python source/test files. The historical model registry and its tests match the pre-0.91.6 Git blob identifiers a520d4cf39427d8f20446f110362134c41f5d8ff and d4a66507c830140e64a21eb31966e690cdc3480b. The scientific registry is a separate module. The 47 operation declarations remain present. The README candidate label had fallen behind and is now aligned to 0.91.10.

A new independent static gate checks selected direct module-level bindings across 16 critical scientific files, including both registries. It detects missing and duplicate declarations, wrong declaration kinds, invalid syntax and oversized source files, without importing or executing the inspected modules. It does not prove successful imports, function behavior or numerical correctness, and deliberately does not infer dynamic or conditional exports. Five regression tests authored.

## Acceptance matrix (all new candidate results pending)

| Gate | Command / evidence |
| --- | --- |
| Source interfaces | python python/omega_foundation_check.py |
| Version agreement | python python/omega_release_check.py |
| Architecture | python python/omega_architecture_check.py |
| Platform runtime | python python/omega_platform_check.py --strict |
| Scientific tests | python -m unittest discover -s python -p "test_*.py" -v |
| Scientific example smoke | python python/omega_lab_check.py |
| Bounded queue load | python python/omega_science_load.py --batches 9 --workers 4 |
| Studio JS | node --test studio/tests/csv_plan.test.cjs studio/tests/report_notice.test.cjs studio/tests/visualization.test.cjs |
| Rust | cargo test --workspace --all-targets; cargo clippy --workspace --all-targets -- -D warnings; cargo build --workspace --release |
| CPU inventory | cargo run --release --example simd_capabilities |
| Native bindings | build optional PyO3; binding tests and omega_native_check.py |
| Platform coverage | manual release CI on Linux, Windows and macOS; separate Android device validation |

The manual release workflow adds source-interface and bounded queue-load gates. Existing mandatory checks remain. No CI dispatch, compilation, test execution, or runtime certification in this increment, per user instruction. No claim that all pending tests pass. Record commit, platform, raw counts, skips and measured limits in the later campaign. Previous successful CI is for an earlier commit, not this candidate. 0.91 implementation milestones are complete at source-candidate level only. Remaining physical memory, GPU, actual SIMD instruction validation, sustained endurance, full installers and industrial acceptance remain outside this milestone.

Next: 0.92 TITAN scientific computing performance development, conditional on resolving any subsequently discovered regressions. Do not label 0.91 as validated before executing the gates.

# OMEGA 1.0 — product quality gates

A score of 10/10 is a target against a declared product scope, not feature parity with every mature scientific framework. Each gate requires evidence tied to a commit, reproducible commands, environment, and raw results. Until then mark it pending. Do not count tests written as tests passed.

| Domain | Acceptance evidence required for the declared scope |
| --- | --- |
| Architecture | Stable documented API, dependency boundaries, integration tests, version migration and compatibility policy. |
| Scientific computing | Reference fixtures against independent numerical implementations, published tolerances, numerical stability and edge-case tests. |
| Mathematics | Exact arithmetic identities and property tests; numerical solvers expose convergence and error bounds where justified. |
| Machine learning | Fixed train/validation/test splits with leakage checks; baseline comparisons, calibration and reproducible metrics on independent data. |
| Deep learning | Gradient checks, optimizer resume equivalence, deterministic CPU training, measured GPU parity where supported. |
| High performance computing | Reproducible time and memory benchmarks against reference implementations on specified hardware; report actual CPU/GPU backend and limits. |
| Language modeling | Versioned tokenizer, corpus provenance and license, held-out perplexity and downstream quality against a baseline; no intelligence claims from synthetic tests. |
| Product maturity | Clean install and upgrade on declared platforms, end-to-end smoke tests, accessible UI and CLI, recoverable storage, security review, release artifacts and user documentation. |

## Mandatory release gates
- All supported-platform CI jobs succeed for the release commit; no unresolved critical/high-severity defects within scope.
- Test count, pass/fail/skip totals, benchmark fixtures, environment and commit are reported separately.
- Dependency and secret audit, bounded resource use, input validation, and explicit user authorization for external actions.
- Defensive cybersecurity and isolated synthetic research only; no uncontrolled execution or autonomous deployment.
- Manual CI profiles remain unchanged; run local tests per increment and full release validation at milestones.
- Do not claim hardware support without a test on that hardware.

## Milestones
0.25: character language baseline and quality gates.
0.26–0.30: trained small language model, checkpoint and independent evaluation.
0.31–0.40: numerical reference suite, unified API and scientific workflows.
0.41–0.60: integration, benchmarks, reproducible builds, interface and recovery.
0.61–0.90: multiplatform hardening, performance and independent review.
1.0: release only after evidence satisfies the agreed scope; dates and scores are not guaranteed.

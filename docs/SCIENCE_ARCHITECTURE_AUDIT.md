# Scientific architecture audit — 0.90.1 candidate

Scope: static consistency of the scientific registry, catalogue and admission credits at parent d6f59f677fe26bfb8b0a66aa0d18cb56b175c8f0, and regression of the catalogue smoke checker. Not a full product certification.

## Confirmed static inventory

47 registered operations, 47 example keys, 47 credit keys; the three key sets match. All operation module labels exist among the 13 declared catalogue modules. Maximum single-operation credit: 32. Seven modules implement structured scientific operations; six document other services.

| Module | Operations |
|---|---:|
| CORE | 3 |
| TITAN | 10 |
| NEWTON | 15 |
| COSMOS | 7 |
| PROMETHEUS | 7 |
| ATHENA | 3 |
| ORACLE | 2 |
| ATLAS, DAEDALUS, AEGIS, SPECTRE, MIRAGE, STUDIO | 0 |

## Corrected defect

The previous smoke checker validated checksum and success status but did not compare the executed plan, operation label, result ID or module to the requested catalogue example. It now checks those identities and passes a separate deep copy to the executor to protect the expected snapshot. This tests report correspondence, not numerical correctness.

Eight local unit tests passed, including three new regressions for mismatched result identity, mutated execution plan and mismatched example name. These tests use doubles, not all real solvers. Local source/test blob hashes checked before updating the branch.

## Remaining verification

Real execution of all 47 examples, integration and historical data compatibility, full dependency audit, Rust compilation, GPU hardware, browser/Android, release CI and distribution builds remain pending. Main and native package unchanged. No CI dispatch.

Local commands:
- python -m unittest discover -s python -p test_omega_lab_check.py -v
- python python/omega_lab_check.py

The latter exercises the actual registered examples and is not claimed to have been run here.

# Industrial foundation 0.91.9 — bounded scientific load preparation

Base: 376ee2e292d6c9555e593ee02b430af642361129.

## Blocking regression corrected

The 0.91.6 increment mistakenly overwrote python/omega_registry.py and python/test_omega_registry.py, which previously implemented and tested the persistent ModelRegistry. This would break imports of the Studio, backups/tests and model registry consumers. Restore both files exactly from c7cada8135af5eec03489ce48f5aff675410e4e0; move the scientific declaration builder and its new tests to omega_operation_registry.py and test_omega_operation_registry.py, respectively. Update the corresponding imports. No database migration. This is a static correction, not a verified successful startup.

## Load campaign

A new CLI creates only a temporary synthetic SQLite database. Up to nine batches of eight tasks, one to four local workers, 144 small numerical operations at maximum. Each batch checks the existing queue admission ceiling. Each completion is checked for unique identity and success, retained reports for fingerprint and independent mean/dot references, and final report/task retention and database integrity. No HTTP requests, existing user database, external targets, persistent agents or network workload. Timings measure complete task transactions including lock wait, not isolated compute speed. Existing SQLite writer serialization remains intentional; no claim of parallel solver acceleration. Retention means the oldest reports are not all available for independent numerical verification.

Commands for the later campaign:
- python python/omega_science_load.py --batches 2 --workers 2
- python python/omega_science_load.py --batches 9 --workers 4

Four new regression tests authored. The five scientific registry tests previously written in 0.91.6 are retained and the overwritten historical model tests restored. No compilation, test run or CI dispatch per instruction. Static comparison and readback only. No endurance or industrial certification. Next: integrated foundation validation and defect review.

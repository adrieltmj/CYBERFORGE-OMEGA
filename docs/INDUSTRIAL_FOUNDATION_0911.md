# Industrial foundation 0.91.1 — scientific architecture contract audit

Base: 7c0e7cde32fc552477c40e55f6a836a52cfd4bc6. Scope: local bounded scientific computing and its metadata.

## Static inventory

The operation registry, example keys and credit keys were compared from the source: 47 entries each, identical sets. Seven modules own plan operations; six declare services. Maximum individual operation credit 32; total plan budget 128. Existing plan limit 16 steps; canonical JSON limit 65536 bytes. These are bounded prototype policies, not measured industrial CPU or memory capacities.

## Architecture findings

- Operation ownership, signatures, examples and fixed credits are maintained in separate modules. Add a single read-only acceptance check for consistency, without executing solvers.
- Admission credits are fixed per operation, not calibrated to actual CPU time, memory or input dimensions.
- Workbench execution is sequential; ATLAS currently analyzes dependency levels but does not schedule those levels concurrently.
- Report validation is structural and checksum-based, not numerical certification or authenticity.
- The Python control bus, storage and UI need explicit versioned interfaces before broader workloads. Preserve existing persisted-report schema and native package versions.

## This increment

New omega_architecture_check.py verifies declared operation coverage, unique module membership, ownership, signature metadata, example binding and positive bounded credits. Eight regression tests added. Manual release workflow adds the metadata gate. The Studio candidate version and declared manifest are aligned to 0.91.1. No solver behavior, resource limit, report schema, or external execution capability changed.

## Deferred validation

Per user instruction, no compilation, unit tests or CI dispatched in this increment. Only static inventory and published-file readback performed. New tests and gate must be executed during the later validation campaign. Previous successful CI 48623418870 belongs to ba101ec, not the current candidate. Hardware and distribution limitations remain.

Next: 0.91.2 standardize scientific interfaces while preserving existing report compatibility.

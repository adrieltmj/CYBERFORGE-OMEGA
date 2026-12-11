# ATHENA 0.96.7 — local dataset governance

Adds DatasetGovernance with append-only named version histories: 16 names,
16 versions per name, 64 versions total. Publish references existing
verified immutable tables and their retained source metadata. Explicit
expected-head compare-and-swap under SQLite BEGIN IMMEDIATE; canonical
SHA-256 link to prior version, metadata description and classification
labels. Classification labels are descriptive, not access controls.
Publishing is an explicit user declaration, not proof that the new
table was derived from its predecessor. Source report may expire under
existing retention. No identity signatures, trusted timestamp, deletion
of history, multi-user RBAC, or external audit anchor. Deletion of any
referenced table is refused; legacy databases without histories accepted.
Three HTTP services, backup/audit verification and five authored tests,
not executed. 96 pure operations, 12 ATHENA. Studio candidate 0.96.7.
Compilation deferred. Next: bounded streaming.

# PROMETHEUS 0.94.1 — scientific AI architecture

Base: 5edc321bb9bee01edbf07ceec2ffee941232ba94.

Adds a bounded, read-only preflight operation ai_dataset_audit for regression
and integer-label classification: shape and finite-value validation,
exact feature overlap, duplicates, constant training columns, class counts,
unseen classes and deterministic normalized SHA-256 split fingerprints.
No training, deployment, network calls or new dependencies.
Maximum 64 rows per split, 16 features, 16 label IDs. These are audit limits,
not an engine-specific training contract. Exact overlap is only a warning;
independence, chronology, target leakage and compatibility are not certified.
Fingerprints are consistency metadata, not authentication or anonymization;
ordinary workbench reports still retain inputs and should not contain secrets.

Read-only GET /api/ai/capabilities inherits local HTTP checks and reports
registered PROMETHEUS operations, signatures and credits. It does not test
hardware or execute models. The audit operation is registered with 4 fixed
policy credits; 59 operations total, 8 in PROMETHEUS. Existing model engines
and registry interfaces remain unchanged. Six tests authored, including HTTP
inventory and workbench integration. No test execution or CI dispatch.
Studio candidate 0.94.1; Rust/native/report schema unchanged.

Next: bounded advanced machine learning.

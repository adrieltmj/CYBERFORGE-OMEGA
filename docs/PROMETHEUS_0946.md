# PROMETHEUS 0.94.6 — controlled continual learning

Base: 5ad84fa9e9bbf31b9e72141a73549cbf0b970ae8.

Adds dense_continual_update: verified existing dense state, explicit new
examples and user-provided replay examples, disjoint historical retention
and recent adaptation validation sets. Up to 64 rows per split, 100 epochs,
150000 parameter-row policy units. Uses the existing bounded CPU Adam
trainer with a fresh optimizer. Four gates compare parent and candidate
cross-entropy and accuracy on both validation sets. A rejected candidate
returns an exact detached parent state; an accepted candidate is recommended
only, never automatically pinned or deployed. Reports fingerprints, lineage,
thresholds, measured validation differences and reasons. Retention validation
must cover every output class; adaptation validation must cover new training
classes. The replay mechanism may mitigate forgetting, not guarantee its
absence. No independent final test, automatic data collection, drift
monitoring or checkpoint optimizer restoration. Existing linear checkpoint
support remains separate. No new dependencies or registry mutation.
Six tests authored, not executed; no compilation or CI dispatch.
66 overall operations, 15 PROMETHEUS, 32 policy credits.
Studio candidate 0.94.6; other versions unchanged.
Next: model optimization.

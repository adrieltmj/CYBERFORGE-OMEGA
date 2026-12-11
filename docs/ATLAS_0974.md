# ATLAS 0.97.4 — scientific load allocation preview

Base: 886ea80149ea3e5a1a7c60b200121fcae72767d9.

Adds atlas_balance_round and local POST /api/workers/balance.
Up to eight jobs and eight declared workers, one new job per worker
per round. Reuses deterministic priority aging and admission validation;
explicit used credits for each worker, residual budget check, excludes
unavailable workers. Exact rational objective: among equal priority
admission vectors minimize sum of squared projected credit utilization,
then choose deterministic lexical worker assignment. Bounded bitmask
dynamic program, at most 256 subsets per step. Registry-based preview
excludes paused/stale declarations and reports their revision digests.
No durable reservation, real load monitoring, runtime estimates,
network dispatch or execution. Credits are not physical resource units.
Registry snapshots may become stale before use; no atomic assignment.
Six tests authored, not executed. 101 registered operations, 3 ATLAS,
24 admission credits for the pure operation. Studio candidate 0.97.4.
Compilation deferred. Next: dependency graph planning.

# ATHENA 0.96.9 — bounded local parallel aggregation

Base: b15aad77964411242949b2cc9be3be878c1cc829.

Adds table_parallel_aggregate. Reuses existing verified serial reference
and exact Fraction accumulators. Explicit 1–4 worker request, up to
8 partitions, 32768 canonical bytes, 32 groups; same schema and table
budgets as the existing operation. Spawned local process pool only
when at least two partitions and sufficient reported CPUs are available.
Worker limit bounded by partition count, no silent serial fallback.
Single active aggregation process pool per parent process. Ordered
reduction preserves first-seen groups, exact integer sums and rational
moments; compares all group summaries with sequential reference.
Optional wall-clock reference and partition-backend timings, including
process startup and shutdown. No guaranteed acceleration: the reference
is also executed, and the timing scopes differ. No hard peak memory or
runtime deadline, distributed workers, GPU support or throughput claims.
Seven tests authored, not executed. No new dependency. 98 operations,
14 ATHENA; 32 admission credits. Studio candidate 0.96.9.
Compilation deferred. Next: data quality acceptance.

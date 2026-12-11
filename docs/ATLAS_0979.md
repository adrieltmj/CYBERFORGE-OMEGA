# ATLAS 0.97.9 — modeled performance optimization

Base: 28a77074eb85e414c15aceec1ee0ec16324e0b09.

Adds atlas_performance_compare, a pure bounded comparison of topological
and critical-first list scheduling for up to 16 admitted scientific DAG
stages and 1–8 homogeneous abstract slots. Explicit integer duration
ticks per stage (1–1000000), uniform cross-slot dependency delay
(0–1000000). Nonpreemptive single-slot jobs, append-only per-slot
placement, no modeled bandwidth contention or transfer resource usage.
Deterministic earliest-finish placement; internal checks for dependency
delay and no overlapping stages. Compare makespan, busy/idle slot time,
utilization, crossing edges, speedup relative to serial modeled work,
critical path and work/slot lower bound. Recommend best of two candidates
and serial baseline; certify model optimum only when bound attained.
Neither heuristic is universally optimal. Sum of edge delays is not
elapsed transfer time. No measurements, actual hardware comparison,
resource reservation, remote network or solver execution. Six tests
authored, not executed. 104 registered operations, 6 ATLAS, 24 admission
credits. Studio candidate 0.97.9. Compilation deferred.
Next: ATLAS acceptance audit.

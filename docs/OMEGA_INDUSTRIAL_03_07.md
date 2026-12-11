# Industrial milestones 03–07 / 60 — CPU execution foundation

Cumulative from 02 THERMAL INTELLIGENCE. Milestone 03 is the recorded next item; titles 04–07 are provisional assignments because the original full register was not available.

| Milestone | Implemented increment | Prepared acceptance |
|---|---|---|
| 03 CPU EXTREME ENGINE | Read-only effective CPU capacity, process affinity and visible cgroup v2 ancestor quota; both auto tuning and scheduler respect these limits | Synthetic nested quota and affinity fixtures |
| 04 MULTICORE SCHEDULING | Memory-sensitive batch-credit ceiling for the existing dependency-aware process scheduler; no change to operation registry | Low/high memory fixture; existing scheduling/report regressions |
| 05 ADAPTIVE ADMISSION | Automatic serial operation and parallel batch boundaries recheck thermal, energy and memory pressure, and stop when required worker capacity falls | Guard tests before dispatch and between units; no partial report |
| 06 MEMORY-AWARE CPU BUDGET | Reserve 512 MiB host headroom and 256 MiB per worker as conservative planning heuristics; unknown available memory restricts auto route to one worker | Known, low and unknown memory fixtures |
| 07 EXECUTION TELEMETRY | Last automatic/explicit serial route reports running/completed/completed_with_errors/paused/aborted and observed wall time through existing autotune/live endpoints | Status and elapsed-time contract; existing report fingerprint retained |

No compilation, test execution or benchmarking was performed. Existing automatic snapshots may be cached for up to three seconds; no guarantee of instantaneous protection. A guard rejects future units, not a solver already running. No OS affinity mutation, clock adjustment, GPU activation, changes to scientific precision, or unrestricted workload expansion. cgroup v1, job objects and physical-core/heterogeneous-core topology are not implemented. Explicit legacy, manual parallel, GPU and cache-miss entry points retain earlier contracts. Memory allowances are heuristics rather than measured process RSS or guaranteed limits. No automatic retry of a paused experiment. Partial in-memory plan results are not returned; earlier committed campaign checkpoints are unaffected. Last-route diagnostics are session-wide, not a per-job historical log. Actual speedup and thermal behavior remain unverified. Final cumulative validation reserved for milestone 60.

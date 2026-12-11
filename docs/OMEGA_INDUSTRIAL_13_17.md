# Industrial milestones 13–17 / 60 — memory and resilient workloads

Provisional numbering; original complete register unavailable. Cumulative from 08–12.

| Milestone | Implemented increment |
|---|---|
| 13 PROTECTED CACHE EXECUTION | Cache misses use a protected serial route, rechecking admission between operations without altering legacy explicit serial semantics |
| 14 BOUNDED SCIENTIFIC CACHE | Valid reports beyond the 64 KiB cache entry limit return normally without insertion; skip counter exposed in cache status |
| 15 STREAM INPUT INTEGRITY | Regular file validation, open descriptor and pathname identity including ctime, time checks inside batches and before complete result |
| 16 CAMPAIGN PREPARATION GOVERNOR | Cooperative time, energy, memory and disk checks during source scan and committed-prefix verification; no computation when preparation is paused |
| 17 TRANSACTIONAL CAMPAIGN RECOVERY | Admission pause rolls back the current plan and returns committed progress with resource-pressure status; resume validates prefix; reject hard-linked input/checkpoint identity |

Seven regression cases prepared. No tests, compilation or benchmarks executed. Existing cache hits retain their behavior. The cache size limit applies to persisted cache entries, not peak RAM or serialization cost. Input identity detects ordinary local file changes, not adversarial mutation or a race replacing a regular file before open. Preparation checks occur every 64 records and streaming time checks every 256 samples; running solvers and blocking I/O are not preempted. Full source and prefix verification still repeats on resume: very large campaigns may require a longer invocation budget. Only admission pauses are treated as resumable; unexpected failures remain errors. Final validation remains milestone 60.

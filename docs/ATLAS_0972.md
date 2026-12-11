# ATLAS 0.97.2 — deterministic scientific task scheduler

Base: f01334650b12543be686cc65140cc25e6edf9ec5.

Adds atlas_schedule_round: one dry-run allocation round for 1–8
validated scientific jobs and 0–8 declared workers. Existing whole-job
admission contract and 32 KiB combined queue/worker canonical input
budget. Caller-supplied waiting ticks, effective priority capped at 2,
stable ordering by effective priority, wait and job ID. Deterministic
augmenting-path bipartite matching, at most one job per available worker;
earlier ranked admitted jobs retain admission while worker assignments
may be rearranged. Explicit busy exclusions, deferred reason codes,
manifest and schedule SHA-256, idle worker inventory. No clock, persistent
reservations, remote calls, execution, real hardware or queue mutations.
No guarantee of starvation freedom across rounds. Six tests authored,
not executed. 100 registered operations, two ATLAS, 16 admission credits.
Studio candidate 0.97.2; compilation deferred. Next: worker lifecycle.

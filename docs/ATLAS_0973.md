# ATLAS 0.97.3 — local scientific worker registry

Base: 62669dee8fca7caa0815a17cee5dcb53f79f9ab4.

Adds WorkerRegistry: up to eight local operator-supplied scientific worker
declarations, validated against the fixed scientific admission contract.
New records start paused. Explicit refresh sets ready/paused and increments
a revision with compare-and-swap SHA-256. A ready declaration is fresh for
60 seconds using controller wall time; a future timestamp is stale. This
is an operator-presence signal, not verified worker liveness. Removal
requires paused state, matching revision and explicit HTTP confirmation.
SQLite transactions, bounded canonical records, backup and audit integrity
checks. Four loopback services: GET /api/workers, POST /api/workers/register,
 /refresh, /remove. No connection addresses, remote discovery, worker
agents, identity authentication, hardware verification, reservations or
automatic scheduling. Existing local queue unchanged. Old databases
without a worker table are accepted. Five tests authored, not executed.
100 pure plan operations (2 ATLAS). Studio candidate 0.97.3.
Compilation deferred. Next: load allocation planning.

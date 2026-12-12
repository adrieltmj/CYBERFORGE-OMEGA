# TITAN HYPERCORE — Intelligent Task Scheduler (16/60)

The existing bounded dependency stages now prioritize contiguous reviewed CPU operations by the longest remaining dependency path weighted by admission credits. Ties retain plan order; serial barriers retain their position within stages. The report is still emitted in original plan order. Credits are not duration estimates; stage barriers remain and no optimal schedule or measured speedup is claimed.

The desktop process pool uses the maximum planned batch width instead of the entire requested worker allowance. Resource checks cover the retained pool before and after batches, and adaptive execution rejects batches if the current credit ceiling falls. Protected serial execution checks admission before returning. Persistent batch execution binds the original task digest and checks resources/time again before committing the transaction. No background execution, forced preemption or automatic retry is introduced. A running operation can exceed a cooperative time budget before control returns. Android's existing single Python worker policy is unchanged.

Targeted regression tests cover deterministic ordering, report equivalence, resource pressure, credit rejection, and durable queue rollback. Build and physical device validation are deferred.

# Industrial foundation 0.91.8 — scientific task recovery and consistency

Base: d90780182d2e4105ae43bb22ebfb823944418a38.

Finding: backup verification checked stored plan length, checksum and operation count, but task replay only checked checksum and then executed the plan. Unvalidated queued metadata could also pass through replay.

Changes:
- A common validate_queued_plan function checks stored byte limit, checksum, JSON plan structure and declared operation count before either replay or snapshot acceptance.
- Replay validates the queued state metadata before invoking the workbench. Invalid state metadata aborts without rewriting the row. An invalid payload/count follows the existing failed-task transition; no solver is invoked. An operator must inspect or explicitly cancel invalid queued metadata; no automatic repair.
- Preserve existing single SQLite transaction for task selection, scientific report insertion and completion; no database migration or new retry mechanism.
- Five regression tests authored, including interruption before report and an injected database error after the completion update, with reopening and manual retry. These tests have not been executed. No actual process kill, power-loss, hardware durability or exactly-once computation claim. A retry may recompute an experiment.

No new dependencies or external execution features. Existing operation and report schemas unchanged. No tests, compilation or CI dispatch per user instruction. Static review and exact GitHub readback only. Next: bounded scientific load-test preparation.

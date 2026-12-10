# Industrial foundation 0.91.5 — bounded scientific report resources

Base: 37154e85a2eb63792631bbe5db98493df1b8acf0.

Finding: the workbench previously bounded each result separately and the final report body, but could fail at the end because combined results or the SHA-256 envelope exceeded the storage limit. A plan could be admitted even if no complete error-only report fit.

Changes:
- Reserve the canonical serialized envelope with one legacy error record per step and a 64-character digest before execution or queue insertion.
- Keep the existing 65536-byte limit, now accounting for the entire envelope. Each successful result replaces its reservation only if the complete envelope fits. If it does not, retain the legacy error record, classify the event RESULT_REJECTED, and never publish that result to subsequent references.
- The existing plan resource preview adds report_limit_bytes, report_reserved_bytes, report_available_bytes, report_admissible, and credit_admissible; admissible now requires both credit and report reservation checks.
- Queue insertion rejects an unreportable plan. Existing queued plans that cannot fit a report may be marked failed under the existing invalid-plan path when executed.
- Report schema, operation catalogue, credit ceiling, database schema, native versions and local-only operation scope unchanged.

This is a serialized-output budget, not a physical CPU/RAM limit. It does not preempt a solver, measure peak allocation, predict result size, or guarantee that all results fit. Reservation is conservative; a plan whose error-only envelope exceeds the cap is rejected even if smaller successful outputs could fit. Repeated serialization (at most one full candidate envelope per accepted operation attempt) adds overhead to be measured later. Six regression tests authored, no execution/compilation/CI dispatch per instruction. Static source review and GitHub readback only. Next: scientific extension contracts, without arbitrary runtime code loading.

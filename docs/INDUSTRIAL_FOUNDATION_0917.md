# Industrial foundation 0.91.7 — local scientific observability

Base: bac7d150976f0b21cae92c6cf36a2a6f7348ee01.

Adds read-only aggregation of the existing process-local 128-event scientific journal. GET /api/events/summary returns retained event counts, successful/failed finished operations, success fraction, per-module counts, mean/median/max wall durations of matched start/finish records, classification counts, and observed plan-computed/plan-failed events. Missing or invalid duration pairs are counted and excluded; starts with no retained finish are counted, not asserted to be still running. No additional collection, external transmission, persistent profiling or input/result content is introduced. Existing event endpoint and report schema unchanged.

All metrics apply only to retained events, not lifetime totals. Timing includes workbench step overhead and uses existing rounded millisecond timestamps; it does not measure kernel CPU time or physical RAM/GPU use. Existing process telemetry remains separate. A plan_computed event is not proof that its report was durably stored. No UI change in this increment. Five regression tests written for empty state, interleaving, missing intervals, bounded retention and local HTTP summary. No execution, compilation or CI dispatch per user instruction. GitHub content readback only. Next: scientific reliability and recovery.

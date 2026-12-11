# ATHENA 0.96.8 — ordered incremental event processing

Base: d6377d07b8812bb7f9475e407b70638d4b1a54da.

Adds stream_window_update: supplied batches of at most 128 events
[sequence, timestamp_ms, integer_or_null], sequences start at zero
and are contiguous, timestamps are nondecreasing, window widths
1–86400000 ms, epoch-aligned nonoverlapping half-open intervals.
Each occupied window is emitted on the next occupied window or explicit
finish; no empty gap windows. Exact bounded integer sums, null counts,
min/max, Float64 mean. Maximum one million events per checkpoint chain,
absolute measurement <=1e9; safe JSON integer sums. Portable SHA-256
checkpoint holds next sequence, last event time, closed event count and
one open aggregate; validation of digest and structural invariants.
No automatic clock, network broker, persistent stream state, late-event
buffering, sliding windows, authenticated provenance or exactly-once
delivery across checkpoint replays. Caller must durably retain checkpoint
and coordinate consumption of emitted results. Seven tests authored,
not executed. No dependencies. 97 operations, 13 ATHENA; 12 admission
credits. Studio candidate 0.96.8. Compilation deferred.
Next: parallel processing optimization.

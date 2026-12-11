# ATHENA 0.96.3 — partitioned data processing

Base: 02508ce73a55d3bbceb79526a742af6e5d647ec1.

Adds table_batch_aggregate: up to eight verified same-schema typed table
partitions (128 rows each, 1024 theoretical total), aggregate byte budget
32768 and maximum 32 groups. Numeric sum, count, null count, min/max,
mean and population variance. Exact rational accumulation of supplied
integer and binary Float64 values and partition-local merge, with Float64
summaries and an exact decimal-string integer sum. No concatenated table
output, no implicit conversion. Optional grouping includes null keys;
first-seen ordering and explicit repeated partition count (duplicates
are counted, not removed). Ordered manifest SHA-256. No external input,
out-of-core storage, parallel execution, or large-scale throughput claims.
Six authored tests, not executed. 92 operations total, 8 ATHENA.
Studio candidate 0.96.3; compilation deferred. Next: advanced statistics.

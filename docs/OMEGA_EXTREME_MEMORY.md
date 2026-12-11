# OMEGA EXTREME MEMORY ENGINE

Two complementary features: adaptive disk-backed memoization and exact streaming statistics. Neither changes OS virtual memory, hardware RAM, numerical precision or scientific operation limits.

## Reproducible cache

Workbench offers an explicit cache execution mode. Nine reviewed local deterministic operations are eligible: describe, dot, polynomial, linear_system, rational_polynomial, rational_interpolate, rational_linear_system, decimal_sqrt and resource_allocate. Plans containing other operations are rejected in this mode; ordinary auto and serial execution remain available. The cache key binds the exact canonical plan and a fingerprint of the local Python source files, Python runtime and platform. Source changes invalidate old entries at startup. All reports must pass checksum, shape, plan binding and successful operation checks. This detects corruption, not malicious rewriting by a party with local database write access.

Cache misses execute normally in serial mode. Cache hits reuse the original report without pretending to execute the solver or generating a synthetic calculation event. Failed operations are not cached. The original report is saved into normal history on either path. Reuse is explicit to avoid contaminating performance learning and to allow deliberate reruns.

Profile-based LRU retention: ECO 8 entries/128 KiB; BALANCED 16/512 KiB; PERFORMANCE 32/1 MiB; WORKSTATION 64/2 MiB. Trimming occurs on inspection or execution. These are logical payload limits, not RAM quotas or physical SQLite file size. Evicted cache records do not delete saved reports or archives. GET /api/cache, POST /api/cache/clear (explicit confirmation), POST /api/plan/cache. Existing backup verification now checks cached report bindings and integrity.

## Exact out-of-core statistics

Use a local UTF-8/ASCII text file with one signed decimal number per line, up to six decimal places and magnitude at most 1,000,000:

```sh
python python/omega_stream_stats.py samples.txt --seconds 3600
```

Count, sum, mean, population variance, minimum, maximum and source SHA-256 are computed using integer fixed-point sufficient statistics and exact rational output strings. No full sample vector is loaded. Memory scales with accumulator bit lengths rather than row count. Adaptive scan batches range from 256 to 16384 lines; pressure and time checks happen between batches. Source must remain unchanged; invalid input, time exhaustion or critical memory/thermal/battery pressure aborts without returning partial statistics. There is no fixed row count ceiling; disk, time and integer/runtime limits still apply. This tool is a local CLI, not an arbitrary file access web API or a general external-memory tensor engine. No streaming checkpoint yet.

Tests are prepared for cache hit/miss, restart, source-version invalidation, retention, integrity, error handling, exact arithmetic and API integration. No compilation or runtime tests have been launched for this increment. The last validated packages predate the autotune, elastic and extreme-memory branches. No measured memory or speed improvement is claimed.

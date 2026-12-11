# ATHENA 0.96.5 — declarative ETL transformations

Base: 72252b310e952bcd4db6dabd919b68e666e7bc1c.

Adds table_pipeline: up to 8 predefined steps (select, rename, filter,
fill_null, deduplicate, stable sort). Validates and fingerprints each
intermediate table, records row counts and ordered lineage manifest.
Null comparisons explicit; nulls last for either sort direction;
deduplication keeps first row by selected keys. No arbitrary code,
input mutation, automatic imputation or external side effects.
Adds table_join: inner/left equijoin, composite keys, exact type matches,
null keys never match, deterministic left/right order, right non-key
columns prefixed right_, collision/width rejection, output row and
canonical byte budgets. Many-to-many expansion guarded. Existing typed
table limits apply throughout. Not an external database ETL scheduler;
no persistence, streaming or distributed execution. Six tests authored,
not executed. 96 registered operations, 12 ATHENA; 16 and 16 credits.
Studio candidate 0.96.5. Compilation deferred.
Next: scientific storage and indexing.

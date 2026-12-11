# ATHENA 0.96.6 — scientific storage and indexing

Base: f1b36baf386af4f34f6909559cb896beb2d02129.

Persistent local SQLite registry, up to 32 immutable content-addressed
typed tables. Pin only verified saved plan results containing a valid
table. Identical content is idempotent and retains its first source report
and operation ID. Distinct content receives a distinct SHA-256 ID; no
named version chains yet. Transactional insertion and removal, exact
column-name index, parameterized SQL, verified read snapshots and
explicit removal confirmation at the existing loopback HTTP boundary.
Five endpoints: GET /api/tables; POST /api/tables/pin, /load, /search,
 /remove (all under /api/tables). Source metadata included in the stored
record checksum. This is integrity, not authenticated provenance.
Backup and audit verify table payloads and index completeness, accepting
legacy databases with no ATHENA tables. Existing report retention
remains 64 per kind; fixed smoke-test assertion to respect that limit.
Six new tests authored, not executed. No additional dependencies.
96 registered pure plan operations, 12 ATHENA; five new stateful services
separate from the plan registry. Studio candidate 0.96.6.
Compilation deferred. Next: governance and lineage.

# Industrial foundation 0.91.2 — scientific operation interface

Base: 3592cb24b17a10258918b9a1a3b28b31bf694db6.

## Finding

The workbench previously passed nested mutable plan arguments directly to registered operations and retained returned objects by reference. It checked JSON serialization but did not require the top-level result to be an object, although the existing report validator requires it.

## Internal contract

- Registered operations receive an independent copy of resolved parameters.
- A successful result must be a dictionary, serializable by the existing bounded canonical JSON encoder (finite JSON numbers, 65536-byte limit).
- A detached JSON snapshot is used for downstream references and the persisted result.
- Invalid result types, numeric/serialization errors and excessive recursion become local step errors using the existing report error shape. Subsequent independent operations can continue.
- Existing 16-step plan limit, 128-credit admission ceiling, scalar/vector/matrix reference rules, report schema 0.47.0 and SHA-256 envelope remain unchanged.
- No new operations, plugin loading, external execution, dependency, or database migration. The overall report envelope may still exceed its aggregate budget; handling that is separate future work. No guarantees about algorithm-specific result schemas, historical byte-for-byte equality or process isolation.

Seven regression tests authored: copy isolation, detached results, invalid output, engine mutation, reused output, local failure and excessive recursion. These are deferred, not passed. No compilation or CI triggered by request. Static inspection and exact published content readback only. Studio candidate metadata updated to 0.91.2; Rust/native/report versions unchanged.

Next: 0.91.3 centralized scientific error classification while retaining the existing report wire format.

# Industrial foundation 0.91.3 — centralized scientific error management

Base: 3c4007a0f83f159ef5cef4dad0489367edb06e6d.

The previous workbench used one generic error message for reference, signature, numerical and output failures. This increment introduces six bounded error categories based on the observed stage and exception type. No inference of root cause from arbitrary exception text.

| Code | Meaning |
|---|---|
| REFERENCE_REJECTED | Earlier numeric result transfer rejected |
| PARAMETERS_REJECTED | Argument binding or snapshot rejected |
| NUMERIC_ERROR | Arithmetic exception during scientific execution |
| EXECUTION_REJECTED | Existing recoverable type/value error during execution |
| RESULT_REJECTED | Output contract or serialization rejected |
| DEPTH_LIMIT | Recursion limit encountered |

Codes are optional fields on failed operation events only; the journal rejects unknown codes and codes on successful/started events. No exception text, inputs, step IDs or results added to the journal. Existing report schema 0.47.0 and generic report message remain unchanged; event schema 1 gets an additive field. Unknown unexpected exceptions still propagate, and the existing plan_failed event is retained. No new exceptions silently swallowed, no process isolation, no automatic retry, no global API error migration.

Seven regression tests authored for classification, privacy, reference/signature errors, invalid results and unexpected failures. No tests, compilation or CI executed per user instruction. Published content readback only. Candidate Studio version 0.91.3; main, Rust/native and report schema versions unchanged. Previous successful CI applies to ba101ec only. Next: configuration management.

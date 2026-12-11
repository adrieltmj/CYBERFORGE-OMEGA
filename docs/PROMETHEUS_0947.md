# PROMETHEUS 0.94.7 — bounded dense model compression

Base: 5183311a69ffc3799973efabd9cc159ccaac85fb.

Adds dense_compression_evaluate: deterministic magnitude pruning of a requested
fraction (0–0.9) of nonzero weights, excluding biases; symmetric signed INT8
quantization per weight/bias segment; actual packed signed bytes encoded in
canonical Base64; positive scales and SHA-256 checksum. The decoder validates
size, encoding, scales, code range, architecture and checksum, and restores
the existing dense Float64 representation. Three gates compare validation
accuracy, cross-entropy and maximum absolute class-probability error.
Rejected candidates retain the exact detached parent model. Candidate
artifact is diagnostic even when rejected. No automatic registry writes.
Validation must cover all output classes; no independent final test.
Raw payload accounting compares 8 bytes per Float64 coefficient against
one INT8 byte plus 8 bytes per segment scale; excludes JSON and metadata.
Base64 length is reported separately. Inference still uses Float64: no
native INT8 or sparse kernels, guaranteed memory saving, or measured speedup.
No new dependency. Six tests authored, no runtime or compilation performed.
67 total operations, 16 PROMETHEUS, 16 policy credits. Studio 0.94.7.
Next: inference engine.

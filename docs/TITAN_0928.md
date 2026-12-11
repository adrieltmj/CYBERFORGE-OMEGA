# TITAN 0.92.8 — scientific matrix workspace reuse

Base: 73e4ad94057a26a0b63a10ace1c7b221590d1071.

Adds PreparedRhs, an immutable owned transposed snapshot, and Matrix::prepare_rhs / multiply_prepared for repeated products with the same right matrix. The default multiply and staged routes share the same packed-column computation. PreparedRhs owns validated data and survives destruction of its source matrix. A new output is still allocated per product. A retained packed matrix occupies its logical Float64 payload for the duration of reuse; this is an opt-in tradeoff, not a reduction in total memory for a single product.

Both explicit and adaptive native parallel multiplication now allocate a single final output Vec and distribute nonoverlapping mutable row slices to scoped workers. No temporary per-worker output Vec or concatenation is needed. All handles are joined before returning; any arithmetic or worker error discards the entire result. Immutable input invariants, checked compensated dot products, row order, matrix size 128, and public Python/report interfaces remain unchanged. No unsafe code or new dependency.

At 128 x 128 the packed RHS contains 131072 bytes (128 KiB). Repeated prepared products avoid re-allocating and copying that logical payload on every subsequent call. Parallel products with more than one worker avoid 131072 bytes of aggregate temporary output payload for the same output size, compared with the previous per-worker vectors plus final output. These are analytical buffer sizes, not measured peak memory savings, allocator overhead, or RSS. The prepared path does not replace the existing 1 KiB compact column path.

Four new Rust tests authored for repeated rectangular products, ownership/cancellation, arithmetic failures, and disjoint parallel output row order. Existing regression tests retained. New benchmark compares full repeated calls at 32, 64 and 128 square sizes, checks independent integer references, reports packing time separately, and alternates five measurements per route. Run later: cargo run --release --example matrix_workspace_benchmark.

Studio source candidate 0.92.8, Rust core 0.66.6; native package/report versions unchanged. No compilation, test execution or CI dispatch per user instruction. Static source review and exact readback only. Performance and actual memory consumption remain unverified. Next: advanced bounded matrix computations.

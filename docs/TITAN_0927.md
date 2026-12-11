# TITAN 0.92.7 — adaptive local scientific parallelism

Base: 964f85d1f78ba6e0ff7feed4eb2cca287182bc8d.

Adds opt-in plan_matrix and multiply_adaptive interfaces for bounded native matrix products. The worker count is the minimum of the explicit 1..8 limit, available_parallelism CPU hint (minimum 1), row count, and max(1, floor(scalar_products / 32768)). The threshold is an initial conservative heuristic, not a measured optimal crossover. The plan records requested limit, CPU hint, selected count and scalar product count. It does not measure utilization, memory bandwidth or thermal throttling. No global pool or nested process execution. Existing explicit worker API preserved. Both matrix paths now partition rows into exactly count contiguous nonempty blocks with at most one row difference. Numerical reduction order within each cell and output row order are preserved. No changed size limits or dependencies.

Five new Rust tests cover worker selection and CPU limits, all row partition configurations up to 128 rows and eight workers, incompatible dimensions, independent integer fixture, cancellation and overflow. No test run. Benchmark compares serial and adaptive full calls for 16,64,128 square inputs, five interleaved measurements per route, verified warmup and independent integer references. Rejects changing CPU hints within a fixture. Run later: cargo run --release --example adaptive_parallel_benchmark. Selected workers describe software tasks, not a guarantee of simultaneous physical cores or speedup. Thread creation and scheduling remain OS-dependent.

Studio 0.92.7, Rust core 0.66.5, native binding/report versions unchanged. No compilation, test execution or CI dispatch per user instruction. Static source readback only. Next: bounded matrix workspace improvements.

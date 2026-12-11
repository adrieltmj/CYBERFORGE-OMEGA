# TITAN 0.99.7

Isolated performance workstream based on accessible 0.66 plus the 0.99.6 reference tests. Reuses matrix columns and skips thread pools for one worker or one task. Preserves compensated summation, native checks, ordering, limits and response schema.

Local copied-kernel microbenchmarks: 250 exact matrix comparisons passed; cancellation and one-worker batch equality passed. Median of five repetitions: 16x8 by 8x16 matrix (1000 calls), 393.64 to 261.87 microseconds; four rows of eight samples (200 calls), 2307.99 to 298.34 microseconds. Timings are environment-dependent, not whole-application or installed-repository measurements.

Run `python -m unittest discover -s python -p test_titan_performance_0997.py -v` and full regression suite before merging. GPU, power, memory, Rust and target-device performance unmeasured; no CI dispatch. Reconcile with actual industrial branch before release.

# ATLAS 0.97.8 — heterogeneous scientific resource planning

Base: da5bf4866111a9ba22ec38f136fe7c6aa3cf21d6.

Adds atlas_resource_plan for whole-job sequential placement. Reviewed
scope: dot, describe, polynomial, heat_grid, dense_train_backend,
dense_inference and heat_batch_backend. Reuses ATLAS plan admission;
explicit stage CPU thread, host RAM and device memory requirements.
Each worker declares residual threads, RAM, available backends and up
to eight GPU descriptors (index, free bytes, FP64 support). CPU-only
operations require python_cpu; explicit backend operations preserve
their selected backend. CUDA requests must cover the solver's declared
payload cap. Sequential maxima, one common GPU for CUDA stages, no
aggregation of separate GPUs' memory. Deterministic best-fit eligible
GPU recommendation and per-worker rejection reasons. No automatic
hardware probing, worker binding, CUDA device selection, resource
reservation, dispatch, real peak-memory certification or fallback.
Declarations and requested budgets are not measured hardware utilization.
Six tests authored, not executed. 103 registered operations, 5 ATLAS,
16 admission credits. Studio candidate 0.97.8. Compilation deferred.
Next: distributed performance planning and comparisons.

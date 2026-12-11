# PROMETHEUS 0.94.10 — industrial AI acceptance preparation

Base: a3d2be7422dc8cb58085aaf56e2ef1979f5c3b35.

Adds an explicit CPU acceptance CLI: python python/omega_prometheus_check.py.
19 fixed independent reference/invariant cases, each run twice through the
workbench with report verification, exact CPU repeat comparison, model and
quantized artifact restoration, forest vote and validation-selection checks.
A separate finite-difference gradient check tests 12 dense coefficients.
Four tests authored. The command does not invoke GPU or mutate the registry.
These bounded fixtures are not an accuracy benchmark, performance test,
security certification, or proof of generalization.

Manual future acceptance (from python directory):
python -m unittest test_omega_prometheus_check
python -m unittest test_omega_training_backend test_omega_inference
Optional CUDA tests require a compatible installed PyTorch/CUDA environment.
Full release and cross-platform compilation remain deferred. No executions
performed in this increment. 70 total registered operations, 19 PROMETHEUS.
Studio candidate 0.94.10, Rust/native/report schema unchanged.
Next: COSMOS 0.95 scientific simulation.

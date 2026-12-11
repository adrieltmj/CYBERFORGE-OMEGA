# COSMOS 0.95.10 — scientific acceptance preparation

Base: 4c5ff1e5f5eb3c66025374696dbbc260c009ada5.

Adds explicit CPU-only acceptance CLI: python python/omega_cosmos_check.py.
24 independent analytic or invariant cases (two runs per operation),
exact report repeat comparison, hash and routing verification, full
registered inventory and physical-contract coverage, eight invalid-input
rejection cases, and a two-resolution RK4 convergence diagnostic.
Checks bounded reference problems, not general physical validity or
continuous error certification. No CUDA execution or timing in the audit.
Four tests authored, not executed; compilation and CI remain deferred.
Manual future acceptance from python directory:
python -m unittest test_omega_cosmos_check test_omega_simulation_backend
Optional hardware tests require appropriate PyTorch/CUDA installation.
87 registered operations, 24 COSMOS. Studio candidate 0.95.10.
Next: ATHENA 0.96 industrial data platform.

# OMEGA 0.99.4 — independent mathematical acceptance

Base ea5b740d203724ff5975c4af855c76da1cb5fbfe. Adds offline CLI python python/omega_industrial_math.py.
Retains 26 existing NEWTON analytic reference cases; adds 10 identity
scenarios using independent rational polynomial evaluations, constructed
linear solutions and scale invariance, least-squares normal equations,
eigenvector residual/orthogonality and spectral invariants, SVD and
four Moore-Penrose identities (rank deficient, wide and zero matrices),
affine interpolation, Simpson refinement, exact binomial probabilities,
Poisson probabilities and tail normalization, quadratic KKT checks,
and manufactured discrete Poisson solution. Tests are fixed, bounded,
deterministic; no database writes or third-party reference solver.
Four additional test methods authored, not executed. Tolerances apply
only to these fixtures; no domain-wide accuracy or industrial certificate.
Compilation deferred. Next: AI validation.

# COSMOS 0.95.6 — numerical quantum mechanics

Base: 473f260fede81df2d65308420e3f71b507fe62aa.

Adds stationary_schrodinger_1d and quantum_evolution_1d for one particle
in a real, time-independent potential, dimensionless units hbar=1,
2–16 interior grid nodes and zero Dirichlet endpoints. Second-order
finite-difference Hamiltonian, existing NEWTON symmetric Jacobi
eigensolver with residual and orthogonality admission checks.
Stationary states report ascending eigenenergies, real eigenvectors
and discrete probability masses. Evolution uses spectral phase factors,
complex amplitudes represented as real/imaginary JSON lists; initial
normalization only, up to 512 nominal steps and 64 sampled states.
Samples are calculated directly at requested times, not stepwise
integration. Checks sampled norm and energy drift, bounded phase
argument. No continuum error certificate, multi-particle, relativistic
or time-dependent-potential simulation. Six authored tests, not executed.
82 overall operations, 19 COSMOS; 16 and 24 admission credits.
Studio candidate 0.95.6; compilation deferred, no new dependency.
Next: astrophysical simulation.

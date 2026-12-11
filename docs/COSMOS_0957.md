# COSMOS 0.95.7 — bounded Newtonian astrophysics

Base: c14e971f1b31b9aa7223e413f47894f5c95571da.

Adds orbital_elements: instantaneous relative two-body invariants, eccentricity,
energy, angular momentum, orbit classification, semimajor axis, periapsis,
apoapsis and period where defined. Near-parabolic and radial degeneracies
explicitly flagged. Adds gravity_nbody: 2–8 moving bodies in 3D, direct
pairwise gravity, velocity Verlet, 4096 steps and 48 trajectory samples.
Normalized units G=1; users must consistently scale their inputs.
No softening. Exclusion radius and conservative local pair timescale
checks at evaluated states; not continuous collision detection or adaptive
integration. Tracks energy, linear and angular momentum at each step.
No relativistic corrections, collision resolution, real ephemerides,
large-N acceleration, or certified accuracy. Six tests authored, not executed.
84 overall operations, 21 COSMOS, 4 and 24 admission credits.
Studio candidate 0.95.7; compilation deferred.
Next: multiphysics simulation.

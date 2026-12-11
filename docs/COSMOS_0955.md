# COSMOS 0.95.5 — bounded electromagnetism

Base: 275a909495209be15fa59a8e3327924860d48c31.

Adds electrostatic_field: vacuum point-charge superposition, up to 16
sources and 64 observation points, 3D electric field and scalar potential,
explicit singularity exclusion radius. Adds charged_particle_uniform:
nonrelativistic Lorentz dynamics in prescribed static uniform electric and
magnetic fields, Boris velocity rotation and trapezoidal position update.
SI units; 4096 steps, 96 trajectory samples, gyro step <=0.1 and conservative
speed budget <=0.01c. Tracks electric work, kinetic energy and work-energy
residual. No self-consistent field evolution, Maxwell wave solver, radiation,
collisions, relativistic corrections or physical certification. Six authored
tests, not executed; no compilation or new dependency.
80 total registered operations, 17 COSMOS, 8 and 16 admission credits.
Studio candidate 0.95.5; other component versions unchanged.
Next: numerical quantum mechanics.

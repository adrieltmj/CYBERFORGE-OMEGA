# COSMOS EXTREME PHYSICS

Three new operations increase the registered plan catalogue from 33 to 36. They create and simulate explicit physical models from parameters supplied by the researcher.

## Gravity
gravity_nbody models 2–16 isolated point masses in three spatial dimensions with softened Newtonian gravity. Velocity Verlet advances the state. Up to 4096 steps, subject to 300000 pair-step interactions and a conservative timestep restriction based on total mass, gravitational constant and softening. The returned trajectory tracks body zero (up to 65 samples); final positions and velocities are returned for all bodies. Energy is kinetic plus softened potential energy. Drift is normalized by the greater of absolute initial total energy, absolute initial potential energy and 1e-30. This is not a universal relative-error bound. Momentum drift is also measured. Units are consistent user-selected units, not inherently SI. Softening alters short-range physics. No collisions, relativistic corrections, planetary ephemerides or automatic step refinement.

## Thermal diffusion
heat_volume models explicit 3D diffusion in a rectangular voxel grid with equal spatial spacing and six fixed boundary faces. Each dimension is 3–12; up to 1728 cells, 512 steps and 500000 cell-step units. The ratio alpha*dt/dx^2 must not exceed 1/6. It checks the discrete maximum principle and returns the flattened final field plus the central z slice. It is not a fluid dynamics or finite-element solver.

## Coupled mechanics
coupled_oscillators models 2–32 masses connected by positive nearest-neighbour Hooke springs in 1D relative displacement coordinates, with free ends and no damping. Velocity Verlet uses a conservative frequency-based step restriction. Up to 8192 steps under a 262144 mass-step budget, with at most 65 sampled states for the first body. Energy and momentum drift diagnostics are returned.

## Integration
Operations are in the fixed registry, examples, admission credits and visual editor. Results Studio interprets saved energy histories as time series; the legacy SI trajectory viewer does not mislabel the new consistent-unit trajectories. The temperature central slice can be inspected as a matrix. A full 3D rendering engine is not yet implemented.

Prepared tests check a softened circular binary, analytical two-mass oscillation, fixed-boundary heat diffusion, input rejection and report integration. Tests and compilation remain deferred to final V59. The limits are programmed budgets, not measured throughput or proven simulation accuracy. Existing plan byte and inter-operation transfer limits remain.

# COSMOS 0.95.2 — advanced classical mechanics

Base: 72785563be987e6104a2f077df14218c5f334bbc.

Adds ideal nonlinear_pendulum and coupled_spring_chain (1–8 masses, fixed
ends, n+1 linear springs). Both use velocity Verlet, bounded timestep
dt*frequency_bound<=0.1, 4096 steps maximum, 96 trajectory samples maximum,
finite-state checks and energy drift tracked at every step. The chain uses
a conservative squared-frequency bound from the mass-scaled stiffness
matrix. Units: SI, radians for angular state; no damping, forcing,
collisions, nonlinear springs or general rigid-body dynamics. Small-angle
period is a reference only, not the nonlinear period. Absolute drift
is always reported; relative drift null at zero initial energy.
No accuracy or industrial certification. Six authored tests include
equilibrium, reversibility, free motion, analytic normal mode, invalid
inputs and workbench integration. Not executed in this increment.
74 overall registered operations, 11 COSMOS, 8 and 16 policy credits.
Studio candidate 0.95.2; other versions unchanged.
Next: fluid dynamics.

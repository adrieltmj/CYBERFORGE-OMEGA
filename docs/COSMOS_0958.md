# COSMOS 0.95.8 — bounded multiphysics

Base: fa59a2f981f3ae1caeed5dc3db40aa37ce7f8535.

Adds thermomechanical_oscillator: symmetric exact damping half-steps,
velocity Verlet spring dynamics, all dissipated mechanical energy stored
in an insulated lumped thermal mass. Temperature in kelvin and capacity
in J/K; thermal storage relative to initial temperature. Tracks mechanical
plus stored thermal energy residual. No temperature-dependent mechanics.
Adds coupled_thermal_transport: periodic 1D fluid advection/diffusion,
solid diffusion, exact local two-temperature exchange in symmetric
half steps. Constant heat capacities per unit length (J/m/K), conductance
per length (W/m/K); conservative explicit transport with CFL/diffusion
checks, energy and temperature-range diagnostics. Up to 128 cells,
2048 transport steps, 4096 mechanical steps and 64 sampled states.
No pressure solver, flow feedback, general multiphysics mesh, phase changes
or industrial accuracy certification. Seven tests authored, not executed.
86 total operations, 23 COSMOS, 16 and 24 admission credits.
Studio candidate 0.95.8; no new dependency; compilation deferred.
Next: explicit CPU/GPU simulation backend.

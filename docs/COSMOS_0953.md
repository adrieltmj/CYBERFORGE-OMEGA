# COSMOS 0.95.3 — scalar computational fluid dynamics

Base: 65c1e9fb6421497cd1b1bb2f39e93db1cf85c7d0.

Adds advection_diffusion_1d (linear upwind flux) and viscous_burgers_1d
(exact scalar Godunov flux for u^2/2). Conservative finite volumes on a
periodic uniform grid, centered diffusive interface flux, explicit time
stepping. Up to 128 cells, 2048 steps and 64 diagnostic samples including
initial and final. Admission rule |speed|*dt/dx + 2*nu*dt/dx^2 <= 1
(linear) or max|u| in place of speed (Burgers); runtime recheck with
roundoff allowance. Tracks integrated scalar conservation, quadratic
integral, total variation, initial-range overshoot and maximum positive
per-step changes. Quadratic integral is not a physical energy certificate.
Returns final field and sampled diagnostics, not full space-time history.
No pressure, multidimensional velocity, turbulence, general boundary
conditions, GPU or Navier–Stokes solver. First-order spatial/time scheme
with numerical diffusion; no continuous error certification.
Seven authored tests: exact shift, diffusion stencil, Godunov flux,
constant state and conservation, rejection, sampling, workbench.
Execution and compilation deferred. 76 total operations, 13 COSMOS,
8 and 16 admission credits. Studio candidate 0.95.3.
Next: thermodynamics.

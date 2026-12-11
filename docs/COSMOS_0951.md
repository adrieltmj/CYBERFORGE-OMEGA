# COSMOS 0.95.1 — industrial simulation architecture

Base: 9ce1e2ab1e85a65c43edc020212a6d57f4ffcc9a.

Adds two fixed operations: simulation_capabilities (read-only inventory
and contracts for seven existing solvers) and simulation_grid_plan (SI
time, spacing and diffusivity/wave-speed input). Plans uniform explicit
heat diffusion in 1D/2D and waves in 1D. Applies respective limits on
alpha*dt/dx^2 (0.5/0.25) or c*dt/dx (1), configurable safety factor, actual
time-step rounding check, grid and solver step budgets. Returns physical
domain, node update estimate and compatible solver parameters. User must
provide valid initial conditions to the actual solver. Stability rule
compliance does not certify accuracy, physical applicability, convergence
or hardware performance. No automatic simulation execution, mandatory
dependencies or hardware allocation. Six tests authored, execution and
compilation deferred. 72 overall registered operations, 9 COSMOS,
2 and 4 policy credits (inventory and planning respectively).
Studio candidate 0.95.1; other component versions unchanged.
Next: advanced classical mechanics.

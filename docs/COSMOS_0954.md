# COSMOS 0.95.4 — analytic thermodynamics

Base: 5f4a93a090fb127d32d18910979e84d82ca234a4.

Adds ideal_gas_process for closed, reversible ideal gas transformations:
isothermal, isobaric, isochoric and adiabatic, constant molar heat capacities.
SI units, Q positive into gas, W positive by gas, delta U = Q-W.
Returns state, heat, work, entropy and first-law arithmetic residual.
Adds carnot_cycle with four explicit legs and state closure, heat absorbed
and rejected, net work, reservoir entropy change and comparison against
the theoretical Carnot efficiency. Temperature and volume bounds apply
to every state. These are ideal analytic models, not real-engine design,
real-gas equations, irreversible processes or certified physical accuracy.
No new dependency. Six tests authored, execution and compilation deferred.
78 total registered operations, 15 COSMOS; 4 and 8 policy credits.
Studio candidate 0.95.4; other versions unchanged.
Next: electromagnetism.

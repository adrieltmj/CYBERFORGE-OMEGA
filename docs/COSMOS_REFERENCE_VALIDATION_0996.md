# COSMOS — reference validation workstream 0.99.6

Status: reference test suite prepared; execution and industrial release approval pending.

Scope: five COSMOS operations in the accessible main baseline (README ends at 0.66). This isolated branch is not a replacement for any later industrial branch; no production solver or main branch was changed.

| Operation | Independent oracle | Acceptance |
| --- | --- | --- |
| oscillator | exact harmonic solution | position error <= 1e-7 + relative allowance; velocity <= 2e-7 + relative allowance; relative energy drift < 1e-7 |
| oscillator | fixed-time RK4 refinement | error ratios between 12 and 20; zero equilibrium exact |
| damped_oscillator | underdamped analytic solution | same absolute allowances; non-increasing sampled energy and final sample |
| heat_diffusion | exact discrete sine mode and continuous heat equation | mixed absolute/relative tolerance 1e-10 + 1e-9*abs(reference); error ratio 3–5 under refinement |
| heat_grid | exact discrete separable mode, affine stationary field | same mixed tolerance; symmetry and bounded extrema |
| wave_line | exact discrete modal phase | same mixed tolerance; fixed endpoints and discrete energy conservation |
| all | invalid configurations | explicit ValueError for specified cases |

Run from repository root:

```sh
python -m unittest discover -s python -p "test_cosmos_reference_0996.py" -v
```

The test suite has twelve test methods, including ten invalid-input subcases. Report actual exit code and failures; do not infer a pass from source inspection. Discrete modal checks verify the discretized equations, not continuum accuracy in every regime. Continuous refinement is evaluated only for the 1D heat and undamped oscillator examples. No experimental data calibration, real-world uncertainty quantification, nonlinear mechanics, CFD, GPU verification, cross-platform testing or formal certification is provided. Reconcile with the actual 0.99.5 branch before integration. Retain full workspace and integration testing for the planned release gates.

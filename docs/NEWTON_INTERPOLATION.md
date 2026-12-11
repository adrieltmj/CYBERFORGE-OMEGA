# NEWTON interpolation integration (unreleased)

The existing piecewise-linear interpolator is exposed as the registered
`linear_interpolate` operation with three fixed admission credits, an
example in the catalogue, and integration tests. No new dependencies.

Input: 2–128 strictly increasing x coordinates and matching y values;
1–256 query points inside the sampled domain. All numeric inputs are bounded
to +/-1e6. The returned integral is the signed area of the piecewise-linear
interpolant, not a guaranteed integral of an unknown underlying function.
Floating-point results are approximate. Extrapolation is rejected.
The current typed exchange policy limits transferable vectors to 128 elements.

Validation commands (not yet executed for this integration):
```sh
python -m unittest discover -s python -p "test_omega_interpolation*.py" -v
python -m unittest discover -s python -p "test_omega_release.py" -v
python -m unittest discover -s python -p "test_*.py" -v
```

This change does not certify the industrial 0.93 milestone or change the
published 0.66.0 Rust version. Merge after regression checks.

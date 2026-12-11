# NEWTON 0.93.8 — natural cubic splines

Base: d0ef4f08868072bec8eb0a97e6264901606d45a0.

Adds a fixed built-in natural cubic spline using tridiagonal Thomas elimination,
with zero second derivatives at both boundary knots. Returns interpolated
values, first derivatives, knot second derivatives and signed integral of the
interpolant. 2–128 samples, 1–256 query points, finite inputs within +/-1e6,
strictly ordered knots with minimum separation 1e-9*max(1, domain span).
No extrapolation, no shape-preservation guarantee, no exact error certificate.
Float64 arithmetic may round; cubic splines may overshoot the sample range.
8 admission credits (administrative policy), 55 registered operations.
Six new tests authored. Full test execution and compilation deferred;
not a certified release. Studio candidate 0.93.8; other component versions unchanged.

# Scientific increment 0.67 — integration candidate

Adds bounded Householder QR least squares and integrates the previously standalone piecewise-linear interpolation into the immutable NEWTON registry, resource policy, and catalogue. ATLAS discovers both operations through the existing catalogue API; no new routes, dependencies, or permissions.

Least squares: at most 128 rows, 32 columns, full column rank required. Inputs are bounded finite real numbers. The residual is a numerical diagnostic, not a certified error bound. Interpolation supports at most 128 samples and 256 query points; no extrapolation. The integral is exact for the piecewise-linear interpolant up to floating-point rounding, not the underlying unknown function. Credits (8 and 3) are administrative weights, not CPU or RAM estimates.

The previous QR unit tests were rerun locally; the new integration tests are supplied but require execution against the full checkout before release. No GitHub Actions dispatch or main-branch change is included. No Android, GPU, browser integration or high-performance claims.

Run: python -m unittest discover -s python -p "test_*.py" -v

## 0.67.2 symmetric spectral solver

Cyclic Jacobi for exactly symmetric real matrices, dimensions 1–16; finite entries within ±1e6. At most 64 sweeps, normalized convergence threshold, ascending eigenvalues and eigenvectors stored by column. Reports maximum elementwise scaled residual and orthogonality error. Rejects nonconvergence. Repeated eigenvalues do not imply unique eigenvectors. No SVD, general nonsymmetric eigensolver, or hardware acceleration yet.

Local targeted validation: eight unit tests and 150 seeded symmetric matrices of dimensions 2–16 compared against numpy.linalg.eigvalsh (seed 67). Largest observed absolute eigenvalue error 9.769962616701378e-15; scaled residuals and orthogonality errors below 1e-12 on these examples. NumPy is only a reference in the local test, not a runtime dependency. Integrated into catalogue and fixed policy (8 credits). Full checkout and CI validation still pending.

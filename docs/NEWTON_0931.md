# NEWTON 0.93.1 — common mathematical diagnostics

Base: ad32e9a492583ef14c066f5bbab337e3d8162a53.

The scaled partial-pivot square solver and Householder least-squares solver previously computed residuals independently. A common bounded real Float64 residual module now computes A*x-b using math.fsum of checked rounded products, validates shapes and finite numeric values, and provides the infinity-norm backward-error diagnostic. Existing solver signatures, size and input bounds, output keys, numerical rank thresholds and registry of 47 scientific operations remain unchanged. The square solver delegates its existing infinity-norm diagnostic; QR delegates its residual vector and retains its existing L2 norm. Nonfinite products and denominator are rejected explicitly. This is not exact arithmetic, a forward-error bound, condition estimate or proof of convergence. No expansion of the public workbench catalogue or Python dependency.

Seven regression tests authored for rectangular and cancellation cases, independent normwise reference, invalid shape/type/value bounds, overflow, and unchanged solver results. The existing static interface gate now includes the common math contract. No compilation, test execution or CI dispatch per user instruction. Exact GitHub readback and source-level review only. Studio source candidate 0.93.1; native and report versions unchanged.

Next: 0.93.2 advanced bounded linear algebra.

# NEWTON EXTREME PRECISION

Four new operations extend the scientific plan catalogue from 29 to 33.

- rational_polynomial: exact addition, multiplication, derivatives and zero-constant antiderivatives of univariate polynomials in ascending coefficient order. Up to 65 coefficients (degree 64), differentiation/integration order 1–8 subject to the degree budget. Outputs include exact rational strings and a readable expression.
- rational_interpolate: creates an exact polynomial from up to 16 distinct rational abscissas. Newton divided differences are converted to monomial coefficients and checked against each original point. Interpolation is not evidence of a valid physical law or extrapolation accuracy.
- rational_linear_system: exact Gaussian elimination for nonsingular square systems through 12 unknowns, with a zero residual checked using rational arithmetic.
- decimal_sqrt: square root with 16–256 significant decimal digits, rounded half-even, and a squared-residual diagnostic. Irrational roots are approximations, not exact rational numbers.

Integer and explicit fraction or decimal strings preserve input precision; binary floats, arbitrary expression execution, scientific notation and nonfinite inputs are rejected by the exact arithmetic API. Inputs have bounded digit counts, intermediate rational numerators and denominators are limited to 4096 bits, and symbolic outputs are bounded. The existing 64 KiB overall report budget remains authoritative. An exact string result can exceed the permitted input string length; full exact-object chaining is deferred. Exact results are stored as strings, not converted into binary floats. The existing numeric reference protocol cannot transfer these objects, and rational arrays use the advanced JSON editor.

This increment also advances creation milestone C1: building symbolic polynomial models from explicit data. It does not implement a general computer algebra system, arbitrary symbolic equations, automatic discovery of laws, or general high-precision transcendental functions.

Unit and integration tests are authored but not executed. No compilation, test run, or benchmark is triggered before the final V59 validation branch. No measured speed or accuracy beyond the algorithms' stated contracts is asserted.

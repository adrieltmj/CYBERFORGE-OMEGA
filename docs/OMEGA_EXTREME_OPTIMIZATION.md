# OMEGA EXTREME OPTIMIZATION ENGINE — C4

Two new registered NEWTON operations extend the scientific catalogue from 37 to 39. Two structured DAEDALUS skills extend the skill library from seven to nine.

## Continuous optimization
box_least_squares minimizes 0.5*||Ax-b||^2 + 0.5*ridge*||x||^2 under independent variable lower and upper bounds. It uses projected gradient with the Frobenius-norm-squared-plus-ridge Lipschitz upper bound, records a nonincreasing objective history, preserves feasibility and reports a first-order optimality-gap estimate. Convexity gives a mathematical lower bound from the linearization on the feasible box; the reported floating-point estimate is not a rigorous interval certificate. Nonconvergence is explicit. Dimensions: up to 128 observations and 32 variables, up to 1024 iterations, subject to (iterations+2)*m*n <= 2,000,000. No general nonlinear objective, mixed constraint, or guaranteed numerical speedup.

## Discrete allocation
resource_allocate solves a single-capacity 0/1 knapsack exactly with integer weights and nonnegative integer values, using descending-capacity dynamic programming. Up to 64 indivisible items and capacity 4096, at most 262144 DP transitions. Ties prefer smaller weight and a deterministic earlier state. The returned selection is checked against the original input for total weight and value. This is not a general mixed-integer solver or a multiobjective optimizer.

## Integration and validation
Both operations are registered in the catalogue, admission policy, eligible ATLAS CPU batches and visual editor output suggestions. DAEDALUS previews the constrained_fit and resource_design skills without execution. ORACLE independent verification does not yet cover these new solvers. Tests include analytical solutions, constraint rejection, deterministic results, exhaustive small knapsack comparisons and plan integration. Tests, compilation and benchmarks remain unexecuted. No measured performance or production readiness is claimed. Final V59 validation remains the designated build gate.

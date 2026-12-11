# NEWTON 0.93.9 — bounded probability and statistical inference

Base: 9d736993734d661f63f41f50cde9bed54f3e4b71.

Three built-in operations: binomial_probability (0–256 trials), poisson_probability
(rate 0–100, count 0–512), and normal_mean_interval (1–128 finite observations,
externally supplied known population sigma, confidence 0.5–0.999).
Both discrete distributions compute PMF, inclusive CDF and strict upper tail
independently using log-domain masses and accurate summation. Poisson sums
through 1024; for rates <=100 the omitted tail is below binary64 precision.
Rare probabilities may underflow; no rigorous rounding certificate.
The mean interval assumes independent identically distributed normal observations
with known population variance. It is not a Student-t interval or prediction interval.
Seven tests authored; full test execution and compilation deferred.
Three new registered operations, 58 total; no new dependencies.
Studio candidate 0.93.9, native/Rust/report versions unchanged.

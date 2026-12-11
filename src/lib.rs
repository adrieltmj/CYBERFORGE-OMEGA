//! Deterministic numerical primitives for scientific workloads.
#![forbid(unsafe_code)]
use std::fmt;

pub const MAX_SAMPLES: usize = 100_000;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ComputeError {
    Empty,
    TooLarge,
    LengthMismatch,
    NonFinite,
    InvalidStep,
    Singular,
    NotSymmetric,
    NotPositiveDefinite,
    InvalidWorkers,
    WorkerFailed,
}
impl fmt::Display for ComputeError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for ComputeError {}

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Summary {
    pub count: usize,
    pub mean: f64,
    pub variance: f64,
    pub min: f64,
    pub max: f64,
}

fn validate(values: &[f64]) -> Result<(), ComputeError> {
    if values.is_empty() {
        return Err(ComputeError::Empty);
    }
    if values.len() > MAX_SAMPLES {
        return Err(ComputeError::TooLarge);
    }
    if values.iter().any(|x| !x.is_finite()) {
        return Err(ComputeError::NonFinite);
    }
    Ok(())
}

fn finite(value: f64) -> Result<f64, ComputeError> {
    if value.is_finite() {
        Ok(value)
    } else {
        Err(ComputeError::NonFinite)
    }
}

/// Welford's online population variance; rejects non-finite intermediates.
pub fn summarize(values: &[f64]) -> Result<Summary, ComputeError> {
    validate(values)?;
    let mut mean = 0.0;
    let mut m2 = 0.0;
    let mut min = values[0];
    let mut max = values[0];
    for (i, &x) in values.iter().enumerate() {
        let delta = finite(x - mean)?;
        mean = finite(mean + delta / (i + 1) as f64)?;
        m2 = finite(m2 + delta * (x - mean))?;
        min = min.min(x);
        max = max.max(x);
    }
    Ok(Summary {
        count: values.len(),
        mean,
        variance: (m2 / values.len() as f64).max(0.0),
        min,
        max,
    })
}

/// Neumaier compensated summation for vector dot products.
pub fn dot(a: &[f64], b: &[f64]) -> Result<f64, ComputeError> {
    validate(a)?;
    validate(b)?;
    if a.len() != b.len() {
        return Err(ComputeError::LengthMismatch);
    }
    dot_prevalidated(a, b)
}

/// Internal numerical kernel for immutable, already validated matrix slices.
/// Keep the length/empty check even here; skip only redundant finiteness scans.
pub(crate) fn dot_prevalidated(a: &[f64], b: &[f64]) -> Result<f64, ComputeError> {
    if a.is_empty() || b.is_empty() {
        return Err(ComputeError::Empty);
    }
    if a.len() > MAX_SAMPLES || b.len() > MAX_SAMPLES {
        return Err(ComputeError::TooLarge);
    }
    if a.len() != b.len() {
        return Err(ComputeError::LengthMismatch);
    }
    let mut sum: f64 = 0.0;
    let mut correction = 0.0;
    for (&x, &y) in a.iter().zip(b) {
        let p = finite(x * y)?;
        let next = finite(sum + p)?;
        correction = finite(correction + if sum.abs() >= p.abs() {
            (sum - next) + p
        } else {
            (p - next) + sum
        })?;
        sum = next;
    }
    finite(sum + correction)
}

/// Experimental four-lane product staging; the compiler may vectorize the
/// independent multiplies. Ordered Neumaier reduction preserves scalar semantics.
/// No explicit SIMD instruction or speedup is guaranteed.
pub fn dot_lanes(a: &[f64], b: &[f64]) -> Result<f64, ComputeError> {
    validate(a)?;
    validate(b)?;
    if a.len() != b.len() {
        return Err(ComputeError::LengthMismatch);
    }
    let mut sum: f64 = 0.0;
    let mut correction = 0.0;
    let mut accumulate = |product: f64| -> Result<(), ComputeError> {
        let p = finite(product)?;
        let next = finite(sum + p)?;
        correction = finite(correction + if sum.abs() >= p.abs() {
            (sum - next) + p
        } else {
            (p - next) + sum
        })?;
        sum = next;
        Ok(())
    };
    let (a_blocks, a_tail) = a.as_chunks::<4>();
    let (b_blocks, b_tail) = b.as_chunks::<4>();
    for (x, y) in a_blocks.iter().zip(b_blocks) {
        let products = [x[0] * y[0], x[1] * y[1], x[2] * y[2], x[3] * y[3]];
        for p in products {
            accumulate(p)?;
        }
    }
    for (&x, &y) in a_tail.iter().zip(b_tail) {
        accumulate(x * y)?;
    }
    finite(sum + correction)
}

#[cfg(test)]
mod lane_tests {
    use super::*;

    #[test]
    fn lane_tail_and_cancellation() {
        let a = [1e16, 1.0, -1e16, 3.0, -2.0, 0.5, 1.0];
        let b = [1.0; 7];
        for len in 1..=a.len() {
            assert_eq!(dot_lanes(&a[..len], &b[..len]), dot(&a[..len], &b[..len]));
        }
    }

    #[test]
    fn lane_errors() {
        assert_eq!(dot_lanes(&[], &[]), Err(ComputeError::Empty));
        assert_eq!(dot_lanes(&[1.0], &[1.0, 2.0]), Err(ComputeError::LengthMismatch));
        assert_eq!(dot_lanes(&[f64::NAN], &[1.0]), Err(ComputeError::NonFinite));
        assert_eq!(dot_lanes(&[1.0, f64::MAX, 1.0, 1.0], &[2.0; 4]), Err(ComputeError::NonFinite));
    }
}

/// Integrate evenly spaced measured samples using the trapezoidal rule.
pub fn trapezoid(values: &[f64], step: f64) -> Result<f64, ComputeError> {
    validate(values)?;
    if !step.is_finite() || step <= 0.0 {
        return Err(ComputeError::InvalidStep);
    }
    if values.len() < 2 {
        return Err(ComputeError::LengthMismatch);
    }
    let mut total = 0.0;
    for pair in values.windows(2) {
        total = finite(total + finite((pair[0] * 0.5 + pair[1] * 0.5) * step)?)?;
    }
    Ok(total)
}

/// Dense scientific matrix operations.
pub mod matrix;

/// Fourier analysis.
pub mod signal;
/// Linear systems and factorizations.
pub mod linear;

/// Bounded parallel numerical operations.
pub mod parallel;

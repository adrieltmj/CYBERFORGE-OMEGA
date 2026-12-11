//! Bounded comparison against the original per-dot validation path.
use cyberforge_omega::{dot, matrix::Matrix, ComputeError};
use std::{hint::black_box, time::Instant};

fn checked_product(a: &Matrix, b: &Matrix) -> Result<Matrix, ComputeError> {
    let (rows, inner) = a.shape();
    let (other, cols) = b.shape();
    if inner != other {
        return Err(ComputeError::LengthMismatch);
    }
    let bt = b.transpose();
    let mut values = Vec::with_capacity(rows * cols);
    for row in a.values().chunks_exact(inner) {
        for col in bt.values().chunks_exact(inner) {
            values.push(dot(row, col)?);
        }
    }
    Matrix::new(rows, cols, values)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    for n in [16usize, 64, 128] {
        let a = Matrix::new(n, n, (0..n*n).map(|i| (i % 17) as f64 - 8.0).collect())?;
        let b = Matrix::new(n, n, (0..n*n).map(|i| (i % 11) as f64 - 5.0).collect())?;
        let reference = checked_product(&a, &b)?;
        // Independent exact integer-valued reference for this bounded fixture.
        for (i, row) in reference.values().chunks_exact(n).enumerate() {
            for (j, actual) in row.iter().enumerate() {
                let expected: i64 = (0..n).map(|k| {
                    ((i*n+k)%17) as i64 - 8
                }).zip((0..n).map(|k| ((k*n+j)%11) as i64 - 5))
                    .map(|(x,y)| x*y).sum();
                assert_eq!(*actual, expected as f64);
            }
        }
        assert_eq!(a.multiply(&b)?, reference);
        let mut checked_times = [0.0; 5];
        let mut optimized_times = [0.0; 5];
        for trial in 0..5 {
            // Alternate order to reduce systematic timing bias.
            for optimized in [trial % 2 == 0, trial % 2 != 0] {
                let started = Instant::now();
                let result = if optimized {
                    black_box(&a).multiply(black_box(&b))?
                } else {
                    checked_product(black_box(&a), black_box(&b))?
                };
                let elapsed = started.elapsed().as_secs_f64() * 1000.0;
                assert_eq!(result, reference);
                black_box(result);
                if optimized {
                    optimized_times[trial] = elapsed;
                } else {
                    checked_times[trial] = elapsed;
                }
            }
        }
        checked_times.sort_by(f64::total_cmp);
        optimized_times.sort_by(f64::total_cmp);
        println!("size={n}, checked_median_ms={:.6}, prevalidated_median_ms={:.6}, avoided_input_finiteness_checks={}",
                 checked_times[2], optimized_times[2], 2*n*n*n);
    }
    Ok(())
}

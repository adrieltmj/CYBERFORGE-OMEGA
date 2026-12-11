//! Repeated scientific matrix products using an immutable prepared right operand.
use cyberforge_omega::matrix::Matrix;
use std::{hint::black_box, time::Instant};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    for n in [32usize, 64, 128] {
        let a = Matrix::new(n, n, (0..n*n).map(|i| (i % 17) as f64 - 8.0).collect())?;
        let b = Matrix::new(n, n, (0..n*n).map(|i| (i % 11) as f64 - 5.0).collect())?;
        let reference = a.multiply(&b)?;
        for (i, row) in reference.values().chunks_exact(n).enumerate() {
            for (j, actual) in row.iter().enumerate() {
                let exact: i64 = (0..n).map(|k| {
                    (((i*n+k)%17) as i64 - 8) * (((k*n+j)%11) as i64 - 5)
                }).sum();
                assert_eq!(*actual, exact as f64);
            }
        }
        let start = Instant::now();
        let packed = black_box(&b).prepare_rhs();
        let prepare_ms = start.elapsed().as_secs_f64() * 1000.0;
        assert_eq!(a.multiply_prepared(&packed)?, reference);
        let mut default = [0.0; 5];
        let mut reused = [0.0; 5];
        for trial in 0..5 {
            for prepared in [trial % 2 == 0, trial % 2 != 0] {
                let start = Instant::now();
                let result = if prepared {
                    black_box(&a).multiply_prepared(black_box(&packed))?
                } else {
                    black_box(&a).multiply(black_box(&b))?
                };
                let elapsed = start.elapsed().as_secs_f64() * 1000.0;
                assert_eq!(result, reference);
                black_box(result);
                if prepared {
                    reused[trial] = elapsed;
                } else {
                    default[trial] = elapsed;
                }
            }
        }
        default.sort_by(f64::total_cmp);
        reused.sort_by(f64::total_cmp);
        println!("size={n}, retained_rhs_payload_bytes={}, prepare_ms={prepare_ms:.6}, default_median_ms={:.6}, reused_median_ms={:.6}",
                 packed.payload_bytes(), default[2], reused[2]);
    }
    Ok(())
}

//! Explicit bounded comparison of default and compact matrix multiplication.
use cyberforge_omega::matrix::Matrix;
use std::{hint::black_box, time::Instant};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let n = 128;
    let a = Matrix::new(n, n, (0..n*n).map(|i| (i % 17) as f64 - 8.0).collect())?;
    let b = Matrix::new(n, n, (0..n*n).map(|i| (i % 11) as f64 - 5.0).collect())?;
    let reference = a.multiply(&b)?;
    assert_eq!(reference, a.multiply_compact(&b)?);
    for compact in [false, true] {
        let mut times = Vec::with_capacity(5);
        for _ in 0..5 {
            let start = Instant::now();
            let result = if compact {
                black_box(&a).multiply_compact(black_box(&b))?
            } else {
                black_box(&a).multiply(black_box(&b))?
            };
            times.push(start.elapsed().as_secs_f64()*1000.0);
            assert_eq!(result, reference);
            black_box(result);
        }
        times.sort_by(f64::total_cmp);
        let name = if compact { "compact" } else { "default" };
        println!("{name}: median_ms={:.6}, min_ms={:.6}, max_ms={:.6}",times[2],times[0],times[4]);
    }
    println!("temporary_rhs_payload_bytes: default={}, compact={}", n*n*8, 128*8);
    Ok(())
}

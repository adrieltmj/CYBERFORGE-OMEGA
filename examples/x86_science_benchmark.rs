//! Local scientific x86 route comparison, also runnable on scalar-only targets.
use cyberforge_omega::{x86_science, matrix::Matrix};
use std::{hint::black_box, time::Instant};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let profile = x86_science::profile();
    let expected_path = profile.preferred_path();
    println!("architecture={}, os={}", std::env::consts::ARCH, std::env::consts::OS);
    println!("x86={}, avx_runtime={}, avx_compiled={}, avx2_runtime={}, avx2_compiled={}, selected_path={expected_path:?}",
             profile.x86, profile.avx_runtime, profile.avx_compiled, profile.avx2_runtime, profile.avx2_compiled);
    for n in [31usize, 64, 128] {
        let a = Matrix::new(n, n, (0..n*n).map(|i| (i % 17) as f64 - 8.0).collect())?;
        let b = Matrix::new(n, n, (0..n*n).map(|i| (i % 11) as f64 - 5.0).collect())?;
        let reference = a.multiply(&b)?;
        // Integer fixture reference, independent of the floating-point kernels.
        for (i, row) in reference.values().chunks_exact(n).enumerate() {
            for (j, actual) in row.iter().enumerate() {
                let exact: i64 = (0..n).map(|k| {
                    (((i*n+k)%17) as i64 - 8) * (((k*n+j)%11) as i64 - 5)
                }).sum();
                assert_eq!(*actual, exact as f64);
            }
        }
        let (warm, path) = a.multiply_x86(&b)?;
        assert_eq!(warm, reference);
        assert_eq!(path, expected_path);
        let mut scalar = [0.0; 5];
        let mut preferred = [0.0; 5];
        for trial in 0..5 {
            for use_preferred in [trial % 2 == 0, trial % 2 != 0] {
                let started = Instant::now();
                let result = if use_preferred {
                    let (result, path) = black_box(&a).multiply_x86(black_box(&b))?;
                    let elapsed = started.elapsed().as_secs_f64() * 1000.0;
                    assert_eq!(path, expected_path);
                    preferred[trial] = elapsed;
                    result
                } else {
                    let result = black_box(&a).multiply(black_box(&b))?;
                    scalar[trial] = started.elapsed().as_secs_f64() * 1000.0;
                    result
                };
                assert_eq!(result, reference);
                black_box(result);
            }
        }
        scalar.sort_by(f64::total_cmp);
        preferred.sort_by(f64::total_cmp);
        println!("size={n}, scalar_median_ms={:.6}, preferred_median_ms={:.6}", scalar[2], preferred[2]);
    }
    println!("instruction_execution_verified=false");
    Ok(())
}

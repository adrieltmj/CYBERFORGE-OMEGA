//! Bounded scientific comparison of explicit serial and adaptive local matrix calls.
use cyberforge_omega::{matrix::Matrix, parallel::{multiply_adaptive, plan_matrix}};
use std::{hint::black_box, time::Instant};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    println!("architecture={}, os={}", std::env::consts::ARCH, std::env::consts::OS);
    for n in [16usize, 64, 128] {
        let a = Matrix::new(n, n, (0..n*n).map(|i| (i % 17) as f64 - 8.0).collect())?;
        let b = Matrix::new(n, n, (0..n*n).map(|i| (i % 11) as f64 - 5.0).collect())?;
        let reference = a.multiply(&b)?;
        for (i, row) in reference.values().chunks_exact(n).enumerate() {
            for (j, value) in row.iter().enumerate() {
                let exact: i64 = (0..n).map(|k| {
                    (((i*n+k)%17) as i64 - 8) * (((k*n+j)%11) as i64 - 5)
                }).sum();
                assert_eq!(*value, exact as f64);
            }
        }
        let initial = plan_matrix(&a, &b, 8)?;
        let (warm, warm_plan) = multiply_adaptive(&a, &b, 8)?;
        assert_eq!(warm, reference);
        assert_eq!(warm_plan, initial);
        let mut serial = [0.0; 5];
        let mut adaptive = [0.0; 5];
        for trial in 0..5 {
            for adapt in [trial % 2 == 0, trial % 2 != 0] {
                let start = Instant::now();
                let result = if adapt {
                    let (result, plan) = multiply_adaptive(black_box(&a), black_box(&b), 8)?;
                    adaptive[trial] = start.elapsed().as_secs_f64() * 1000.0;
                    // Do not mix different CPU configurations in one timing summary.
                    assert_eq!(plan, initial, "CPU availability changed; repeat benchmark");
                    result
                } else {
                    let result = black_box(&a).multiply(black_box(&b))?;
                    serial[trial] = start.elapsed().as_secs_f64() * 1000.0;
                    result
                };
                assert_eq!(result, reference);
                black_box(result);
            }
        }
        serial.sort_by(f64::total_cmp);
        adaptive.sort_by(f64::total_cmp);
        println!("size={n}, cpu_hint={}, selected_workers={}, scalar_products={}, serial_median_ms={:.6}, adaptive_median_ms={:.6}",
                 initial.available_cpu_hint, initial.workers, initial.scalar_products, serial[2], adaptive[2]);
    }
    Ok(())
}

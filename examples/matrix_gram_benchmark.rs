//! Compare bounded scientific Gram products against general multiplication.
use cyberforge_omega::matrix::Matrix;
use std::{hint::black_box, time::Instant};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    println!("architecture={}, os={}", std::env::consts::ARCH, std::env::consts::OS);
    for (rows, cols) in [(32usize, 16usize), (64, 64), (128, 128)] {
        let a = Matrix::new(rows, cols, (0..rows*cols).map(|i| (i % 17) as f64 - 8.0).collect())?;
        let reference = a.transpose().multiply(&a)?;
        // Independent exact integer reference for bounded integer-valued fixtures.
        for (i, row) in reference.values().chunks_exact(cols).enumerate() {
            for (j, value) in row.iter().enumerate() {
                let expected: i64 = (0..rows).map(|k| {
                    (((k*cols+i)%17) as i64 - 8) * (((k*cols+j)%17) as i64 - 8)
                }).sum();
                assert_eq!(*value, expected as f64);
            }
        }
        assert_eq!(a.gram_columns()?, reference);
        let mut general = [0.0; 5];
        let mut symmetric = [0.0; 5];
        for trial in 0..5 {
            for use_gram in [trial % 2 == 0, trial % 2 != 0] {
                let start = Instant::now();
                let result = if use_gram {
                    black_box(&a).gram_columns()?
                } else {
                    black_box(&a).transpose().multiply(black_box(&a))?
                };
                let elapsed = start.elapsed().as_secs_f64() * 1000.0;
                assert_eq!(result, reference);
                black_box(result);
                if use_gram {
                    symmetric[trial] = elapsed;
                } else {
                    general[trial] = elapsed;
                }
            }
        }
        general.sort_by(f64::total_cmp);
        symmetric.sort_by(f64::total_cmp);
        println!("rows={rows}, cols={cols}, general_dot_products={}, symmetric_dot_products={}, general_median_ms={:.6}, symmetric_median_ms={:.6}",
                 cols * cols, cols * (cols + 1) / 2, general[2], symmetric[2]);
    }
    Ok(())
}

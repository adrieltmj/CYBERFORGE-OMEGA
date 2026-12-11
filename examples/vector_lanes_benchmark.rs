//! Compare software staging widths for bounded scientific vector products.
use cyberforge_omega::{dot, dot_lanes_width, ComputeError, LaneWidth};
use std::{hint::black_box, time::Instant};

fn calculate(a: &[f64], b: &[f64], width: Option<LaneWidth>) -> Result<f64, ComputeError> {
    match width {
        None => dot(a, b),
        Some(width) => dot_lanes_width(a, b, width),
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let cases = [(None, "scalar"), (Some(LaneWidth::Two), "lanes2"),
                 (Some(LaneWidth::Four), "lanes4"), (Some(LaneWidth::Eight), "lanes8")];
    println!("architecture={}, os={}", std::env::consts::ARCH, std::env::consts::OS);
    for n in [127usize, 4096, 65537] {
        let a: Vec<f64> = (0..n).map(|i| (i % 17) as f64 - 8.0).collect();
        let b: Vec<f64> = (0..n).map(|i| (i % 11) as f64 - 5.0).collect();
        let exact: i64 = (0..n).map(|i| ((i % 17) as i64 - 8) * ((i % 11) as i64 - 5)).sum();
        for (width, _) in cases {
            assert_eq!(calculate(&a, &b, width)?, exact as f64);
        }
        let mut samples = [[0.0; 5]; 4];
        for trial in 0..5 {
            for offset in 0..cases.len() {
                let index = (offset + trial) % cases.len();
                let start = Instant::now();
                let value = calculate(black_box(&a), black_box(&b), cases[index].0)?;
                let elapsed = start.elapsed().as_secs_f64() * 1000.0;
                assert_eq!(value, exact as f64);
                black_box(value);
                samples[index][trial] = elapsed;
            }
        }
        for ((_, name), times) in cases.iter().zip(samples.iter_mut()) {
            times.sort_by(f64::total_cmp);
            println!("length={n}, path={name}, median_ms={:.6}, min_ms={:.6}, max_ms={:.6}",
                     times[2], times[0], times[4]);
        }
    }
    println!("instruction_execution_verified=false");
    Ok(())
}

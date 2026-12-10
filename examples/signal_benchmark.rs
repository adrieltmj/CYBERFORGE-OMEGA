//! Local numerical benchmark; timings are illustrative, not a performance gate.
use cyberforge_omega::signal::fft_real;
use std::{f64::consts::PI, hint::black_box, time::Instant};

fn main() {
    let n = 1024;
    let x: Vec<f64> = (0..n).map(|i| (2.0*PI*7.0*i as f64/n as f64).sin()).collect();
    let start = Instant::now();
    let f = fft_real(black_box(&x)).expect("valid input");
    let fft_time = start.elapsed();
    let start = Instant::now();
    let direct: Vec<(f64,f64)> = (0..n).map(|k| {
        x.iter().enumerate().fold((0.0,0.0), |(r,m),(j,v)| {
            let t = -2.0*PI*(j*k) as f64/n as f64;
            (r+v*t.cos(),m+v*t.sin())
        })
    }).collect();
    let dft_time = start.elapsed();
    let max_error = f.iter().zip(&direct).map(|(a,b)| (a.re-b.0).hypot(a.im-b.1)).fold(0.0,f64::max);
    assert!(max_error < 1e-7, "reference mismatch: {max_error}");
    println!("n={n}, fft_us={}, dft_us={}, max_error={max_error:e}", fft_time.as_micros(), dft_time.as_micros());
}

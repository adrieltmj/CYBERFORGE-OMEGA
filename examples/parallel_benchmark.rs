//! Measure serial and parallel dense multiplication with equal outputs.
use cyberforge_omega::{matrix::Matrix, parallel::multiply};
use std::{hint::black_box,time::Instant};

fn main() {
    let n=128;
    let a=Matrix::new(n,n,(0..n*n).map(|i| (i%17) as f64-8.).collect()).unwrap();
    let b=Matrix::new(n,n,(0..n*n).map(|i| (i%13) as f64-6.).collect()).unwrap();
    let reference=a.multiply(&b).unwrap();
    for workers in [1,2,4,8] {
        let mut timings=Vec::new();
        for _ in 0..5 {
            let start=Instant::now();
            let result=multiply(black_box(&a),black_box(&b),workers).unwrap();
            timings.push(start.elapsed().as_micros());
            assert_eq!(result,reference);
        }
        timings.sort_unstable();
        println!("requested_workers={workers}, median_us={}",timings[2]);
    }
}

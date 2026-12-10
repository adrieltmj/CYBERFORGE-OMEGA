//! Radix-2 Fourier transform for finite, sampled scientific signals.
use crate::{finite, ComputeError};
use std::f64::consts::PI;

pub const MAX_FFT: usize = 16_384;

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Complex {
    pub re: f64,
    pub im: f64,
}

impl Complex {
    fn product(self, rhs: Self) -> Result<Self, ComputeError> {
        Ok(Self {
            re: finite(self.re * rhs.re - self.im * rhs.im)?,
            im: finite(self.re * rhs.im + self.im * rhs.re)?,
        })
    }
}

/// Forward transform uses a negative exponent; inverse divides by n.
/// Input must have power-of-two length, from 1 through MAX_FFT.
pub fn fft(input: &[Complex], inverse: bool) -> Result<Vec<Complex>, ComputeError> {
    let n = input.len();
    if n == 0 {
        return Err(ComputeError::Empty);
    }
    if n > MAX_FFT {
        return Err(ComputeError::TooLarge);
    }
    if !n.is_power_of_two() {
        return Err(ComputeError::LengthMismatch);
    }
    if input.iter().any(|z| !z.re.is_finite() || !z.im.is_finite()) {
        return Err(ComputeError::NonFinite);
    }
    let mut data = input.to_vec();
    let mut j = 0;
    for i in 1..n {
        let mut bit = n >> 1;
        while j & bit != 0 {
            j ^= bit;
            bit >>= 1;
        }
        j ^= bit;
        if i < j {
            data.swap(i, j);
        }
    }
    let mut width = 2;
    while width <= n {
        let theta = (if inverse { 2.0 * PI } else { -2.0 * PI }) / width as f64;
        for block in data.chunks_exact_mut(width) {
            let (left, right) = block.split_at_mut(width / 2);
            for (k, (a, b)) in left.iter_mut().zip(right).enumerate() {
                let angle = theta * k as f64;
                let (sin, cos) = angle.sin_cos();
                let v = b.product(Complex { re: cos, im: sin })?;
                let u = *a;
                *a = Complex { re: finite(u.re + v.re)?, im: finite(u.im + v.im)? };
                *b = Complex { re: finite(u.re - v.re)?, im: finite(u.im - v.im)? };
            }
        }
        width *= 2;
    }
    if inverse {
        for z in &mut data {
            z.re /= n as f64;
            z.im /= n as f64;
        }
    }
    Ok(data)
}

pub fn fft_real(input: &[f64]) -> Result<Vec<Complex>, ComputeError> {
    if input.len() > MAX_FFT {
        return Err(ComputeError::TooLarge);
    }
    fft(&input.iter().map(|&re| Complex { re, im: 0.0 }).collect::<Vec<_>>(), false)
}

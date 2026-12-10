//! Bounded linear systems and positive-definite matrix factorization.
use crate::{finite, matrix::Matrix, ComputeError};

/// Gaussian elimination with scaled partial pivoting.
/// Rejects singular and numerically near-singular pivots relative to row scale.
pub fn solve(a: &Matrix, rhs: &[f64]) -> Result<Vec<f64>, ComputeError> {
    let (n, cols) = a.shape();
    if n != cols || rhs.len() != n {
        return Err(ComputeError::LengthMismatch);
    }
    if rhs.iter().any(|x| !x.is_finite()) {
        return Err(ComputeError::NonFinite);
    }
    let mut data = a.values().to_vec();
    let mut b = rhs.to_vec();
    let mut scales: Vec<f64> = data.chunks_exact(n)
        .map(|r| r.iter().map(|x| x.abs()).fold(0.0, f64::max)).collect();
    if scales.contains(&0.0) {
        return Err(ComputeError::Singular);
    }
    for k in 0..n {
        let mut pivot = k;
        let mut ratio = 0.0;
        for (r, &scale) in scales.iter().enumerate().skip(k) {
            let score = finite(data[r*n+k].abs()/scale)?;
            if score > ratio {
                ratio = score;
                pivot = r;
            }
        }
        if ratio <= 16.0 * f64::EPSILON * n as f64 {
            return Err(ComputeError::Singular);
        }
        if pivot != k {
            for c in 0..n { data.swap(k*n+c, pivot*n+c); }
            b.swap(k,pivot);
            scales.swap(k,pivot);
        }
        for r in k+1..n {
            let factor = finite(data[r*n+k] / data[k*n+k])?;
            data[r*n+k] = 0.0;
            for c in k+1..n {
                data[r*n+c] = finite(data[r*n+c] - factor * data[k*n+c])?;
            }
            b[r] = finite(b[r] - factor*b[k])?;
        }
    }
    let mut x = vec![0.0; n];
    for r in (0..n).rev() {
        let mut value = b[r];
        for (c, &xc) in x.iter().enumerate().skip(r+1) {
            value = finite(value - data[r*n+c]*xc)?;
        }
        x[r] = finite(value/data[r*n+r])?;
    }
    Ok(x)
}

/// Lower triangular Cholesky factor L, such that A approximately equals L L^T.
/// Requires exact symmetry and positive pivots; rejects non-finite intermediates.
pub fn cholesky(a: &Matrix) -> Result<Matrix, ComputeError> {
    let (n, cols) = a.shape();
    if n != cols {
        return Err(ComputeError::LengthMismatch);
    }
    let v = a.values();
    let mut l = vec![0.0; n*n];
    for i in 0..n {
        for j in 0..=i {
            if v[i*n+j] != v[j*n+i] {
                return Err(ComputeError::NotSymmetric);
            }
            let mut s = v[i*n+j];
            for k in 0..j {
                s = finite(s-l[i*n+k]*l[j*n+k])?;
            }
            l[i*n+j] = if i == j {
                if s <= 0.0 { return Err(ComputeError::NotPositiveDefinite); }
                s.sqrt()
            } else {
                finite(s/l[j*n+j])?
            };
        }
    }
    Matrix::new(n,n,l)
}

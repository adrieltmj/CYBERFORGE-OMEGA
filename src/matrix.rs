//! Bounded dense linear algebra for numerical research.
use crate::{dot_validated, finite, ComputeError};

pub const MAX_DIMENSION: usize = 128;

#[derive(Debug, Clone, PartialEq)]
pub struct Matrix {
    rows: usize,
    cols: usize,
    data: Vec<f64>,
}
impl Matrix {
    pub fn new(rows: usize, cols: usize, data: Vec<f64>) -> Result<Self, ComputeError> {
        if rows == 0 || cols == 0 {
            return Err(ComputeError::Empty);
        }
        if rows > MAX_DIMENSION || cols > MAX_DIMENSION {
            return Err(ComputeError::TooLarge);
        }
        if data.len() != rows * cols {
            return Err(ComputeError::LengthMismatch);
        }
        if data.iter().any(|x| !x.is_finite()) {
            return Err(ComputeError::NonFinite);
        }
        Ok(Self { rows, cols, data })
    }
    pub fn shape(&self) -> (usize, usize) {
        (self.rows, self.cols)
    }
    pub fn values(&self) -> &[f64] {
        &self.data
    }
    pub fn transpose(&self) -> Self {
        let mut data = vec![0.0; self.data.len()];
        // Small tiles bound the active input/output footprint and retain
        // contiguous output segments. Portable safe Rust, including ARM64.
        const TILE: usize = 16;
        for r0 in (0..self.rows).step_by(TILE) {
            for c0 in (0..self.cols).step_by(TILE) {
                for c in c0..(c0 + TILE).min(self.cols) {
                    let offset = c * self.rows;
                    for r in r0..(r0 + TILE).min(self.rows) {
                        data[offset + r] = self.data[r * self.cols + c];
                    }
                }
            }
        }
        Self { rows: self.cols, cols: self.rows, data }
    }
    pub fn multiply(&self, rhs: &Self) -> Result<Self, ComputeError> {
        if self.cols != rhs.rows {
            return Err(ComputeError::LengthMismatch);
        }
        let transposed = rhs.transpose();
        let mut data = Vec::with_capacity(self.rows * rhs.cols);
        for row in self.data.chunks_exact(self.cols) {
            for col in transposed.data.chunks_exact(rhs.rows) {
                // Matrix::new guarantees finite, nonempty bounded slices;
                // transpose preserves that invariant, and shapes were checked.
                data.push(dot_validated(row, col)?);
            }
        }
        Self::new(self.rows, rhs.cols, data)
    }
    pub fn add(&self, rhs: &Self) -> Result<Self, ComputeError> {
        if self.shape() != rhs.shape() {
            return Err(ComputeError::LengthMismatch);
        }
        let data = self.data.iter().zip(&rhs.data)
            .map(|(a,b)| finite(a+b)).collect::<Result<Vec<_>,_>>()?;
        Self::new(self.rows, self.cols, data)
    }
    pub fn identity(n: usize) -> Result<Self, ComputeError> {
        if n == 0 { return Err(ComputeError::Empty); }
        if n > MAX_DIMENSION { return Err(ComputeError::TooLarge); }
        let mut data = vec![0.0; n*n];
        for i in 0..n { data[i*n+i] = 1.0; }
        Self::new(n,n,data)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn m(r:usize,c:usize,x:&[f64])->Matrix { Matrix::new(r,c,x.to_vec()).unwrap() }
    #[test]
    fn rectangular_product() {
        let a=m(2,3,&[1.,2.,3.,4.,5.,6.]);
        let b=m(3,2,&[7.,8.,9.,10.,11.,12.]);
        assert_eq!(a.multiply(&b).unwrap(),m(2,2,&[58.,64.,139.,154.]));
    }
    #[test]
    fn transpose_roundtrip() {
        let a=m(2,3,&[1.,2.,3.,4.,5.,6.]);
        assert_eq!(a.transpose().values(), &[1.,4.,2.,5.,3.,6.]);
        assert_eq!(a.transpose().transpose(),a);
    }
    #[test]
    fn identity_product() {
        let a=m(2,3,&[1.,2.,3.,4.,5.,6.]);
        assert_eq!(a.multiply(&Matrix::identity(3).unwrap()).unwrap(),a);
        assert_eq!(Matrix::identity(2).unwrap().multiply(&a).unwrap(),a);
    }
    #[test]
    fn addition() {
        assert_eq!(m(1,2,&[1.,2.]).add(&m(1,2,&[3.,4.])).unwrap().values(), &[4.,6.]);
    }
    #[test]
    fn incompatible() {
        assert_eq!(m(1,2,&[1.,2.]).multiply(&m(1,2,&[1.,2.])),Err(ComputeError::LengthMismatch));
    }
    #[test]
    fn addition_shape() {
        assert_eq!(m(1,2,&[1.,2.]).add(&m(2,1,&[1.,2.])),Err(ComputeError::LengthMismatch));
    }
    #[test]
    fn empty() {
        assert_eq!(Matrix::new(0,1,vec![]),Err(ComputeError::Empty));
    }
    #[test]
    fn oversized() {
        assert_eq!(Matrix::new(usize::MAX,2,vec![]),Err(ComputeError::TooLarge));
        assert_eq!(Matrix::identity(129),Err(ComputeError::TooLarge));
    }
    #[test]
    fn wrong_length() {
        assert_eq!(Matrix::new(2,2,vec![1.]),Err(ComputeError::LengthMismatch));
    }
    #[test]
    fn nonfinite() {
        assert_eq!(Matrix::new(1,1,vec![f64::NAN]),Err(ComputeError::NonFinite));
    }
    #[test]
    fn overflow() {
        assert_eq!(m(1,1,&[f64::MAX]).multiply(&m(1,1,&[2.])),Err(ComputeError::NonFinite));
        assert_eq!(m(1,1,&[f64::MAX]).add(&m(1,1,&[f64::MAX])),Err(ComputeError::NonFinite));
    }
    #[test]
    fn tiled_transpose_edge_shapes() {
        for (r,c) in [(1,128),(128,1),(15,17),(17,31),(33,65),(128,128)] {
            let a=Matrix::new(r,c,(0..r*c).map(|i| i as f64).collect()).unwrap();
            let t=a.transpose();
            assert_eq!(t.shape(),(c,r));
            for i in 0..r {
                for j in 0..c {
                    assert_eq!(t.values()[j*r+i],a.values()[i*c+j]);
                }
            }
            assert_eq!(t.transpose(),a);
        }
    }
    #[test]
    fn optimized_matches_checked_dot_bitwise() {
        for (r,k,c) in [(1,3,1),(3,17,5),(17,33,19),(32,128,16),(128,128,128)] {
            let a=Matrix::new(r,k,(0..r*k).map(|i| ((i%31) as f64-15.)/7.).collect()).unwrap();
            let b=Matrix::new(k,c,(0..k*c).map(|i| ((i%23) as f64-11.)/9.).collect()).unwrap();
            let result=a.multiply(&b).unwrap();
            for i in 0..r {
                for j in 0..c {
                    let col: Vec<f64>=(0..k).map(|n| b.values()[n*c+j]).collect();
                    let expected=crate::dot(&a.values()[i*k..(i+1)*k],&col).unwrap();
                    assert_eq!(result.values()[i*c+j].to_bits(),expected.to_bits());
                }
            }
        }
    }
    #[test]
    fn validated_dot_rejects_intermediate_overflow() {
        let a=m(1,2,&[f64::MAX,f64::MAX]);
        let b=m(2,1,&[1.,1.]);
        assert_eq!(a.multiply(&b),Err(ComputeError::NonFinite));
    }
    #[test]
    fn cancellation() {
        assert_eq!(m(1,3,&[1e16,1.,-1e16]).multiply(&m(3,1,&[1.,1.,1.])).unwrap().values(), &[1.]);
    }
}

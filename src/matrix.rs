//! Bounded dense linear algebra for numerical research.
use crate::{arm64::{self, Arm64Path}, dot_lanes_prevalidated, dot_prevalidated, dot_staged, finite, ComputeError, x86_science::{self, X86Path}};

pub const MAX_DIMENSION: usize = 128;

#[derive(Debug, Clone, PartialEq)]
pub struct Matrix {
    rows: usize,
    cols: usize,
    data: Vec<f64>,
}
/// Immutable packed columns for repeated products with the same right operand.
/// Owns a validated transposed snapshot; no borrow of mutable external storage.
#[derive(Debug, Clone, PartialEq)]
pub struct PreparedRhs {
    transposed: Matrix,
}

impl PreparedRhs {
    pub fn shape(&self) -> (usize, usize) {
        let (columns, inner) = self.transposed.shape();
        (inner, columns)
    }

    /// Logical packed Float64 data only, not allocation overhead or process RSS.
    pub fn payload_bytes(&self) -> usize {
        std::mem::size_of_val(self.transposed.values())
    }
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
        for r in 0..self.rows {
            for c in 0..self.cols {
                data[c * self.rows + r] = self.data[r * self.cols + c];
            }
        }
        Self { rows: self.cols, cols: self.rows, data }
    }
    pub fn multiply(&self, rhs: &Self) -> Result<Self, ComputeError> {
        self.multiply_with(rhs, dot_prevalidated)
    }

    /// Pack the right operand once for repeated scientific products.
    pub fn prepare_rhs(&self) -> PreparedRhs {
        PreparedRhs { transposed: self.transpose() }
    }

    /// Reuse immutable packed columns without allocating another transpose.
    pub fn multiply_prepared(&self, rhs: &PreparedRhs) -> Result<Self, ComputeError> {
        self.multiply_packed(&rhs.transposed, dot_prevalidated)
    }
    /// Experimental lane-staged path; opt-in, with the same ordered reduction.
    pub fn multiply_lanes(&self, rhs: &Self) -> Result<Self, ComputeError> {
        self.multiply_with(rhs, dot_lanes_prevalidated)
    }
    /// Opt-in ARM64-oriented software path, with an explicit scalar fallback.
    pub fn multiply_arm64(&self, rhs: &Self) -> Result<(Self, Arm64Path), ComputeError> {
        let path = arm64::profile().preferred_path();
        let product = match path {
            Arm64Path::Scalar => self.multiply(rhs),
            Arm64Path::TwoLaneCandidate => self.multiply_with(rhs, dot_staged::<2>),
        }?;
        Ok((product, path))
    }
    /// Opt-in x86-oriented software path, with explicit route reporting.
    pub fn multiply_x86(&self, rhs: &Self) -> Result<(Self, X86Path), ComputeError> {
        let path = x86_science::profile().preferred_path();
        let product = match path {
            X86Path::Scalar => self.multiply(rhs),
            X86Path::FourLaneCandidate => self.multiply_lanes(rhs),
        }?;
        Ok((product, path))
    }
    fn multiply_with(&self, rhs: &Self, product: fn(&[f64], &[f64]) -> Result<f64, ComputeError>) -> Result<Self, ComputeError> {
        if self.cols != rhs.rows {
            return Err(ComputeError::LengthMismatch);
        }
        self.multiply_packed(&rhs.transpose(), product)
    }

    fn multiply_packed(&self, packed: &Self, product: fn(&[f64], &[f64]) -> Result<f64, ComputeError>) -> Result<Self, ComputeError> {
        if self.cols != packed.cols {
            return Err(ComputeError::LengthMismatch);
        }
        let mut data = Vec::with_capacity(self.rows * packed.rows);
        for row in self.data.chunks_exact(self.cols) {
            for col in packed.data.chunks_exact(packed.cols) {
                data.push(product(row, col)?);
            }
        }
        Self::new(self.rows, packed.rows, data)
    }
    /// Opt-in memory-oriented product: one fixed column buffer, no full transpose.
    /// Uses the same compensated dot product and does not promise faster execution.
    pub fn multiply_compact(&self, rhs: &Self) -> Result<Self, ComputeError> {
        if self.cols != rhs.rows {
            return Err(ComputeError::LengthMismatch);
        }
        let mut column = [0.0; MAX_DIMENSION];
        let mut data = vec![0.0; self.rows * rhs.cols];
        for c in 0..rhs.cols {
            for (slot, row) in column[..rhs.rows].iter_mut().zip(rhs.data.chunks_exact(rhs.cols)) {
                *slot = row[c];
            }
            for (r, row) in self.data.chunks_exact(self.cols).enumerate() {
                data[r * rhs.cols + c] = dot_prevalidated(row, &column[..rhs.rows])?;
            }
        }
        Self::new(self.rows, rhs.cols, data)
    }
    /// Checked matrix-vector product without allocating a column matrix.
    pub fn multiply_vector(&self, vector: &[f64]) -> Result<Vec<f64>, ComputeError> {
        if vector.len() != self.cols {
            return Err(ComputeError::LengthMismatch);
        }
        if vector.iter().any(|x| !x.is_finite()) {
            return Err(ComputeError::NonFinite);
        }
        self.data.chunks_exact(self.cols)
            .map(|row| dot_prevalidated(row, vector))
            .collect()
    }

    /// Row Gram matrix A A^T. Compute the upper triangle once and mirror it.
    /// The original ordered, checked compensated dot product is preserved.
    pub fn gram_rows(&self) -> Result<Self, ComputeError> {
        let n = self.rows;
        let mut data = vec![0.0; n * n];
        for (i, left) in self.data.chunks_exact(self.cols).enumerate() {
            for (j, right) in self.data.chunks_exact(self.cols).enumerate().skip(i) {
                let value = dot_prevalidated(left, right)?;
                data[i * n + j] = value;
                data[j * n + i] = value;
            }
        }
        Self::new(n, n, data)
    }

    /// Column Gram matrix A^T A; pack columns once, then exploit symmetry.
    /// This is an uncentered Gram matrix, not a covariance estimate.
    pub fn gram_columns(&self) -> Result<Self, ComputeError> {
        self.transpose().gram_rows()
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
    fn lane_rectangular_product() {
        let a=m(2,5,&[1.,2.,3.,4.,5.,6.,7.,8.,9.,10.]);
        let b=m(5,2,&[1.,2.,3.,4.,5.,6.,7.,8.,9.,10.]);
        assert_eq!(a.multiply_lanes(&b),a.multiply(&b));
        assert_eq!(a.multiply_lanes(&a),Err(ComputeError::LengthMismatch));
    }
    #[test]
    fn prevalidated_lanes_numeric_parity() {
        let a = m(1, 5, &[1e16, 1.0, -1e16, 2.0, 3.0]);
        let b = m(5, 2, &[1.0, 2.0, 1.0, 2.0, 1.0, 2.0, 1.0, 2.0, 1.0, 2.0]);
        assert_eq!(a.multiply_lanes(&b).unwrap().values(), &[6.0, 12.0]);
        let large = m(1, 1, &[f64::MAX]);
        assert_eq!(large.multiply_lanes(&m(1, 1, &[2.0])), Err(ComputeError::NonFinite));
    }

    #[test]
    fn arm64_route_matrix_parity() {
        let a = m(1, 5, &[1e16, 1.0, -1e16, 2.0, 3.0]);
        let b = m(5, 2, &[1.0, 2.0, 1.0, 2.0, 1.0, 2.0, 1.0, 2.0, 1.0, 2.0]);
        let (result, path) = a.multiply_arm64(&b).unwrap();
        assert_eq!(result.values(), &[6.0, 12.0]);
        assert_eq!(path, arm64::profile().preferred_path());
        assert_eq!(a.multiply_arm64(&a), Err(ComputeError::LengthMismatch));
        let large = m(1, 1, &[f64::MAX]);
        assert_eq!(large.multiply_arm64(&m(1, 1, &[2.0])), Err(ComputeError::NonFinite));
    }

    #[test]
    fn x86_route_matrix_parity() {
        let a = m(1, 5, &[1e16, 1.0, -1e16, 2.0, 3.0]);
        let b = m(5, 2, &[1.0, 2.0, 1.0, 2.0, 1.0, 2.0, 1.0, 2.0, 1.0, 2.0]);
        let (result, path) = a.multiply_x86(&b).unwrap();
        assert_eq!(result.values(), &[6.0, 12.0]);
        assert_eq!(path, x86_science::profile().preferred_path());
        assert_eq!(a.multiply_x86(&a), Err(ComputeError::LengthMismatch));
        let large = m(1, 1, &[f64::MAX]);
        assert_eq!(large.multiply_x86(&m(1, 1, &[2.0])), Err(ComputeError::NonFinite));
    }

    #[test]
    fn prepared_rhs_repeated_rectangular_products() {
        let b = m(3, 2, &[7., 8., 9., 10., 11., 12.]);
        let packed = b.prepare_rhs();
        assert_eq!(packed.shape(), (3, 2));
        assert_eq!(packed.payload_bytes(), 48);
        let a = m(2, 3, &[1., 2., 3., 4., 5., 6.]);
        assert_eq!(a.multiply_prepared(&packed).unwrap().values(), &[58., 64., 139., 154.]);
        let c = m(1, 3, &[2., 0., 1.]);
        assert_eq!(c.multiply_prepared(&packed).unwrap().values(), &[25., 28.]);
        assert_eq!(a.multiply_prepared(&packed), a.multiply(&b));
        assert_eq!(b.values(), &[7., 8., 9., 10., 11., 12.]);
    }

    #[test]
    fn prepared_rhs_owned_snapshot() {
        let packed = {
            let rhs = m(3, 1, &[1., 1., 1.]);
            rhs.prepare_rhs()
        };
        let a = m(1, 3, &[1e16, 1., -1e16]);
        assert_eq!(a.multiply_prepared(&packed).unwrap().values(), &[1.]);
        assert_eq!(m(1, 1, &[2.]).multiply_prepared(&packed), Err(ComputeError::LengthMismatch));
    }

    #[test]
    fn prepared_rhs_preserves_numeric_failures() {
        let rhs = m(2, 1, &[2., 1.]).prepare_rhs();
        assert_eq!(m(1, 2, &[f64::MAX, 1.]).multiply_prepared(&rhs), Err(ComputeError::NonFinite));
        let rhs = m(2, 1, &[1., 1.]).prepare_rhs();
        assert_eq!(m(1, 2, &[f64::MAX, f64::MAX]).multiply_prepared(&rhs), Err(ComputeError::NonFinite));
    }

    #[test]
    fn compact_rectangular_matches_default() {
        for (rows, inner, cols) in [(1,1,1), (2,3,5), (7,13,9), (128,128,128), (128,1,128)] {
            let a = Matrix::new(rows, inner, (0..rows*inner).map(|i| (i % 17) as f64 - 8.0).collect()).unwrap();
            let b = Matrix::new(inner, cols, (0..inner*cols).map(|i| (i % 11) as f64 - 5.0).collect()).unwrap();
            assert_eq!(a.multiply_compact(&b), a.multiply(&b));
        }
    }
    #[test]
    fn compact_cancellation() {
        let a = m(1,3,&[1e16,1.,-1e16]);
        let b = m(3,2,&[1.,2.,1.,2.,1.,2.]);
        assert_eq!(a.multiply_compact(&b).unwrap().values(), &[1.,2.]);
    }
    #[test]
    fn compact_rejects_incompatible_shapes() {
        let a = m(1,2,&[1.,2.]);
        assert_eq!(a.multiply_compact(&a), Err(ComputeError::LengthMismatch));
    }
    #[test]
    fn compact_rejects_overflow() {
        let a = m(1,1,&[f64::MAX]);
        let b = m(1,1,&[2.]);
        assert_eq!(a.multiply_compact(&b), Err(ComputeError::NonFinite));
    }
    #[test]
    fn compact_preserves_inputs() {
        let a = m(2,3,&[1.,2.,3.,4.,5.,6.]);
        let b = m(3,2,&[7.,8.,9.,10.,11.,12.]);
        let before = (a.clone(),b.clone());
        assert_eq!(a.multiply_compact(&b).unwrap().values(), &[58.,64.,139.,154.]);
        assert_eq!((a,b),before);
    }
    #[test]
    fn prevalidated_reference_rectangular() {
        for (rows, inner, cols) in [(1, 1, 1), (2, 3, 5), (7, 13, 9), (64, 64, 64), (128, 1, 128)] {
            let a = Matrix::new(rows, inner, (0..rows*inner).map(|i| (i % 17) as f64 - 8.0).collect()).unwrap();
            let b = Matrix::new(inner, cols, (0..inner*cols).map(|i| (i % 11) as f64 - 5.0).collect()).unwrap();
            let bt = b.transpose();
            let expected = a.values().chunks_exact(inner).flat_map(|row| {
                bt.values().chunks_exact(inner).map(move |col| crate::dot(row, col).unwrap())
            }).collect::<Vec<_>>();
            assert_eq!(a.multiply(&b).unwrap().values(), expected.as_slice());
            assert_eq!(a.multiply_compact(&b).unwrap().values(), expected.as_slice());
            assert_eq!(crate::parallel::multiply(&a, &b, 2).unwrap().values(), expected.as_slice());
        }
    }

    #[test]
    fn prevalidated_preserves_numeric_failures() {
        for (left, right) in [([f64::MAX, 1.0], [2.0, 1.0]),
                             ([f64::MAX, f64::MAX], [1.0, 1.0])] {
            let a = m(1, 2, &left);
            let b = m(2, 1, &right);
            assert_eq!(crate::dot(&left, &right), Err(ComputeError::NonFinite));
            assert_eq!(a.multiply(&b), Err(ComputeError::NonFinite));
            assert_eq!(a.multiply_compact(&b), Err(ComputeError::NonFinite));
            assert_eq!(crate::parallel::multiply(&a, &b, 2), Err(ComputeError::NonFinite));
        }
    }

    #[test]
    fn matrix_vector_rectangular_and_cancellation() {
        let a = m(2, 3, &[1., 2., 3., 4., 5., 6.]);
        assert_eq!(a.multiply_vector(&[7., 8., 9.]).unwrap(), vec![50., 122.]);
        let a = m(1, 3, &[1e16, 1., -1e16]);
        assert_eq!(a.multiply_vector(&[1.; 3]).unwrap(), vec![1.]);
    }

    #[test]
    fn matrix_vector_errors() {
        let a = m(1, 2, &[1., 2.]);
        assert_eq!(a.multiply_vector(&[]), Err(ComputeError::LengthMismatch));
        assert_eq!(a.multiply_vector(&[1.]), Err(ComputeError::LengthMismatch));
        assert_eq!(a.multiply_vector(&[f64::NAN, 1.]), Err(ComputeError::NonFinite));
        let a = m(1, 1, &[f64::MAX]);
        assert_eq!(a.multiply_vector(&[2.]), Err(ComputeError::NonFinite));
    }

    #[test]
    fn rectangular_gram_exact_reference() {
        let a = m(2, 3, &[1., 2., 3., 4., 5., 6.]);
        let rows = a.gram_rows().unwrap();
        let columns = a.gram_columns().unwrap();
        assert_eq!(rows.shape(), (2, 2));
        assert_eq!(rows.values(), &[14., 32., 32., 77.]);
        assert_eq!(columns.shape(), (3, 3));
        assert_eq!(columns.values(), &[17., 22., 27., 22., 29., 36., 27., 36., 45.]);
        assert_eq!(rows.transpose(), rows);
        assert_eq!(columns.transpose(), columns);
        assert_eq!(a.values(), &[1., 2., 3., 4., 5., 6.]);
    }

    #[test]
    fn gram_matches_full_products_at_boundaries() {
        for (rows, cols) in [(1, 1), (1, 128), (128, 1), (7, 13), (128, 128)] {
            let a = Matrix::new(rows, cols, (0..rows*cols).map(|i| (i % 17) as f64 - 8.0).collect()).unwrap();
            let at = a.transpose();
            assert_eq!(a.gram_rows(), a.multiply(&at));
            assert_eq!(a.gram_columns(), at.multiply(&a));
        }
    }

    #[test]
    fn gram_cancellation_and_overflow() {
        let a = m(2, 3, &[1e16, 1., -1e16, 1., 1., 1.]);
        let gram = a.gram_rows().unwrap();
        assert_eq!(gram.values()[1], 1.);
        assert_eq!(gram.values()[2], 1.);
        let a = m(1, 1, &[f64::MAX]);
        assert_eq!(a.gram_rows(), Err(ComputeError::NonFinite));
        assert_eq!(a.gram_columns(), Err(ComputeError::NonFinite));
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
    fn cancellation() {
        assert_eq!(m(1,3,&[1e16,1.,-1e16]).multiply(&m(3,1,&[1.,1.,1.])).unwrap().values(), &[1.]);
    }
}

//! Cross-path scientific numerical acceptance fixtures for the TITAN candidate.
use cyberforge_omega::{matrix::Matrix, parallel, ComputeError};

#[test]
fn all_matrix_paths_against_independent_integer_reference() {
    for (rows, inner, cols) in [(1usize, 1usize, 1usize), (7, 13, 9), (31, 32, 29), (128, 128, 128)] {
        let a = Matrix::new(rows, inner, (0..rows*inner).map(|i| (i % 17) as f64 - 8.0).collect()).unwrap();
        let b = Matrix::new(inner, cols, (0..inner*cols).map(|i| (i % 11) as f64 - 5.0).collect()).unwrap();
        let expected: Vec<f64> = (0..rows).flat_map(|i| {
            (0..cols).map(move |j| {
                let exact: i64 = (0..inner).map(|k| {
                    (((i*inner+k)%17) as i64 - 8) * (((k*cols+j)%11) as i64 - 5)
                }).sum();
                exact as f64
            })
        }).collect();
        let packed = b.prepare_rhs();
        let results = [
            a.multiply(&b).unwrap(),
            a.multiply_compact(&b).unwrap(),
            a.multiply_lanes(&b).unwrap(),
            a.multiply_prepared(&packed).unwrap(),
            a.multiply_arm64(&b).unwrap().0,
            a.multiply_x86(&b).unwrap().0,
            parallel::multiply(&a, &b, 4).unwrap(),
            parallel::multiply_adaptive(&a, &b, 8).unwrap().0,
        ];
        for result in results {
            assert_eq!(result.shape(), (rows, cols));
            assert_eq!(result.values(), expected.as_slice());
        }
    }
}

#[test]
fn cross_path_cancellation_and_overflow() {
    let a = Matrix::new(3, 5, [1e16, 1.0, -1e16, 2.0, 3.0].repeat(3)).unwrap();
    let b = Matrix::new(5, 2, [1.0, 2.0].repeat(5)).unwrap();
    let packed = b.prepare_rhs();
    let expected = [6.0, 12.0].repeat(3);
    for result in [
        a.multiply(&b),
        a.multiply_compact(&b),
        a.multiply_lanes(&b),
        a.multiply_prepared(&packed),
        a.multiply_arm64(&b).map(|v| v.0),
        a.multiply_x86(&b).map(|v| v.0),
        parallel::multiply(&a, &b, 4),
        parallel::multiply_adaptive(&a, &b, 8).map(|v| v.0),
    ] {
        assert_eq!(result.unwrap().values(), expected.as_slice());
    }
    let a = Matrix::new(3, 1, vec![f64::MAX; 3]).unwrap();
    let b = Matrix::new(1, 2, vec![2.0; 2]).unwrap();
    let packed = b.prepare_rhs();
    for result in [
        a.multiply(&b),
        a.multiply_compact(&b),
        a.multiply_lanes(&b),
        a.multiply_prepared(&packed),
        a.multiply_arm64(&b).map(|v| v.0),
        a.multiply_x86(&b).map(|v| v.0),
        parallel::multiply(&a, &b, 4),
        parallel::multiply_adaptive(&a, &b, 8).map(|v| v.0),
    ] {
        assert_eq!(result, Err(ComputeError::NonFinite));
    }
}

#[test]
fn gram_and_vector_independent_rectangular_reference() {
    let a = Matrix::new(3, 2, vec![1.0, 2.0, 3.0, 4.0, 5.0, 6.0]).unwrap();
    assert_eq!(a.multiply_vector(&[2.0, 3.0]).unwrap(), vec![8.0, 18.0, 28.0]);
    assert_eq!(a.gram_columns().unwrap().values(), &[35.0, 44.0, 44.0, 56.0]);
    assert_eq!(a.gram_rows().unwrap().values(), &[5.0, 11.0, 17.0, 11.0, 25.0, 39.0, 17.0, 39.0, 61.0]);
}

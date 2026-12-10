use cyberforge_omega::{matrix::Matrix, parallel::{multiply, summarize_batch, MAX_BATCH}, summarize, ComputeError};

#[test]
fn ordered_batch() {
    let sets = vec![vec![1.,2.,3.],vec![9.,10.],vec![-4.],vec![2.;100]];
    let expected: Vec<_> = sets.iter().map(|s| summarize(s)).collect();
    for workers in [1,2,4,8] {
        assert_eq!(summarize_batch(&sets,workers).unwrap(),expected);
    }
}
#[test]
fn empty_batch() {
    assert!(summarize_batch(&[],2).unwrap().is_empty());
}
#[test]
fn partial_error() {
    let sets = vec![vec![1.],vec![],vec![f64::NAN],vec![4.]];
    let out = summarize_batch(&sets,4).unwrap();
    assert_eq!(out[0].unwrap().mean,1.);
    assert_eq!(out[1],Err(ComputeError::Empty));
    assert_eq!(out[2],Err(ComputeError::NonFinite));
    assert_eq!(out[3].unwrap().mean,4.);
}
#[test]
fn worker_limits() {
    for n in [0,9,usize::MAX] {
        assert_eq!(summarize_batch(&[],n),Err(ComputeError::InvalidWorkers));
    }
}
#[test]
fn count_limit() {
    assert_eq!(summarize_batch(&vec![vec![1.];MAX_BATCH+1],2),Err(ComputeError::TooLarge));
}
#[test]
fn total_limit() {
    assert_eq!(summarize_batch(&vec![vec![1.;100_000];5],2),Err(ComputeError::TooLarge));
}
#[test]
fn single_set_limit() {
    assert_eq!(summarize_batch(&[vec![1.;100_001]],2),Err(ComputeError::TooLarge));
}
#[test]
fn parallel_matrix_matches_serial() {
    let a = Matrix::new(37,19,(0..37*19).map(|i| ((i%13) as f64)-6.).collect()).unwrap();
    let b = Matrix::new(19,23,(0..19*23).map(|i| ((i%11) as f64)-5.).collect()).unwrap();
    let expected = a.multiply(&b).unwrap();
    for n in [1,2,3,4,8] { assert_eq!(multiply(&a,&b,n).unwrap(),expected); }
}
#[test]
fn matrix_worker_limit() {
    let a=Matrix::identity(2).unwrap();
    assert_eq!(multiply(&a,&a,0),Err(ComputeError::InvalidWorkers));
}
#[test]
fn matrix_mismatch() {
    let a=Matrix::identity(2).unwrap();
    let b=Matrix::identity(3).unwrap();
    assert_eq!(multiply(&a,&b,2),Err(ComputeError::LengthMismatch));
}
#[test]
fn matrix_overflow() {
    let a=Matrix::new(2,1,vec![f64::MAX,1.]).unwrap();
    let b=Matrix::new(1,1,vec![2.]).unwrap();
    assert_eq!(multiply(&a,&b,2),Err(ComputeError::NonFinite));
}
#[test]
fn one_row() {
    let a=Matrix::new(1,2,vec![3.,4.]).unwrap();
    let b=Matrix::new(2,1,vec![5.,6.]).unwrap();
    assert_eq!(multiply(&a,&b,8).unwrap().values(), &[39.]);
}

use cyberforge_omega::{dot, summarize, trapezoid, ComputeError, MAX_SAMPLES};

#[test]
fn summary_reference() {
    let s = summarize(&[1.0, 2.0, 3.0, 4.0]).unwrap();
    assert_eq!(s.count, 4);
    assert_eq!(s.mean, 2.5);
    assert_eq!(s.variance, 1.25);
    assert_eq!((s.min, s.max), (1.0, 4.0));
}
#[test]
fn constant_variance() {
    assert_eq!(summarize(&[7.0; 100]).unwrap().variance, 0.0);
}
#[test]
fn singleton() {
    assert_eq!(summarize(&[-2.0]).unwrap().mean, -2.0);
}
#[test]
fn stable_offset() {
    let s = summarize(&[1e12, 1e12 + 1.0, 1e12 + 2.0]).unwrap();
    assert!((s.variance - 2.0 / 3.0).abs() < 1e-12);
}
#[test]
fn empty() {
    assert_eq!(summarize(&[]), Err(ComputeError::Empty));
}
#[test]
fn nonfinite() {
    assert_eq!(summarize(&[f64::NAN]), Err(ComputeError::NonFinite));
}
#[test]
fn overflow() {
    assert_eq!(summarize(&[f64::MAX, -f64::MAX]), Err(ComputeError::NonFinite));
}
#[test]
fn capacity() {
    assert_eq!(summarize(&vec![1.0; MAX_SAMPLES + 1]), Err(ComputeError::TooLarge));
}
#[test]
fn dot_reference() {
    assert_eq!(dot(&[1.0, 2.0, 3.0], &[4.0, 5.0, 6.0]), Ok(32.0));
}
#[test]
fn compensated_dot() {
    assert_eq!(dot(&[1e16, 1.0, -1e16], &[1.0; 3]), Ok(1.0));
}
#[test]
fn mismatch() {
    assert_eq!(dot(&[1.0], &[1.0, 2.0]), Err(ComputeError::LengthMismatch));
}
#[test]
fn dot_overflow() {
    assert_eq!(dot(&[f64::MAX], &[2.0]), Err(ComputeError::NonFinite));
}
#[test]
fn integral_linear() {
    assert_eq!(trapezoid(&[0.0, 1.0, 2.0], 1.0), Ok(2.0));
}
#[test]
fn integral_bad_step() {
    assert_eq!(trapezoid(&[1.0, 2.0], 0.0), Err(ComputeError::InvalidStep));
}
#[test]
fn integral_singleton() {
    assert_eq!(trapezoid(&[1.0], 1.0), Err(ComputeError::LengthMismatch));
}
#[test]
fn cli_json() {
    let out = std::process::Command::new(env!("CARGO_BIN_EXE_cyberforge-omega"))
        .args(["stats", "1", "2", "3", "4"])
        .output().unwrap();
    assert!(out.status.success());
    assert_eq!(String::from_utf8(out.stdout).unwrap().trim(),
        r#"{"count":4,"mean":2.5,"variance":1.25,"min":1,"max":4}"#);
}
#[test]
fn cli_invalid() {
    let out = std::process::Command::new(env!("CARGO_BIN_EXE_cyberforge-omega"))
        .args(["stats", "NaN"]).output().unwrap();
    assert!(!out.status.success());
}

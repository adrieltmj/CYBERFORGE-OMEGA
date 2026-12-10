use cyberforge_omega::{
    linear::{cholesky, solve}, matrix::Matrix,
    signal::{fft, fft_real, Complex, MAX_FFT}, ComputeError,
};
use std::f64::consts::PI;

fn near(a: f64, b: f64) {
    assert!((a-b).abs() <= 1e-9 * (1.0+b.abs()), "{a} != {b}");
}
fn mat(n: usize, data: &[f64]) -> Matrix {
    Matrix::new(n,n,data.to_vec()).unwrap()
}
#[test]
fn fft_impulse() {
    for z in fft_real(&[1.,0.,0.,0.]).unwrap() {
        near(z.re,1.);
        near(z.im,0.);
    }
}
#[test]
fn fft_constant() {
    let f=fft_real(&[2.;8]).unwrap();
    near(f[0].re,16.);
    for z in &f[1..] { near(z.re,0.); near(z.im,0.); }
}
#[test]
fn fft_direct_reference() {
    let x: Vec<_>=(0..32).map(|i| (i as f64*0.7).sin()+0.2*i as f64).collect();
    for (k,z) in fft_real(&x).unwrap().iter().enumerate() {
        let (re,im)=x.iter().enumerate().fold((0.,0.),|(r,m),(j,v)| {
            let t=-2.*PI*(j*k) as f64/x.len() as f64;
            (r+v*t.cos(),m+v*t.sin())
        });
        near(z.re,re); near(z.im,im);
    }
}
#[test]
fn fft_inverse_roundtrip() {
    let x:Vec<_>=(0..64).map(|i| Complex{re:(i as f64).sin(),im:(i as f64).cos()}).collect();
    let y=fft(&fft(&x,false).unwrap(),true).unwrap();
    for (a,b) in x.iter().zip(y) { near(a.re,b.re); near(a.im,b.im); }
}
#[test]
fn fft_singleton() {
    let x=[Complex{re:2.,im:-3.}];
    assert_eq!(fft(&x,true).unwrap(), x);
}
#[test]
fn fft_invalid_lengths() {
    assert_eq!(fft_real(&[]),Err(ComputeError::Empty));
    assert_eq!(fft_real(&[1.;3]),Err(ComputeError::LengthMismatch));
    assert_eq!(fft_real(&vec![0.;MAX_FFT+1]),Err(ComputeError::TooLarge));
}
#[test]
fn fft_nonfinite() {
    assert_eq!(fft_real(&[f64::NAN]),Err(ComputeError::NonFinite));
    assert_eq!(fft_real(&[f64::MAX;2]),Err(ComputeError::NonFinite));
}
#[test]
fn fft_maximum() {
    let f=fft_real(&vec![1.;MAX_FFT]).unwrap();
    near(f[0].re,MAX_FFT as f64);
    assert!(f[1..].iter().all(|z| z.re.abs()<1e-9 && z.im.abs()<1e-9));
}
#[test]
fn solve_reference() {
    let x=solve(&mat(2,&[3.,2.,1.,2.]),&[14.,10.]).unwrap();
    near(x[0],2.); near(x[1],4.);
}
#[test]
fn solve_pivot() {
    let x=solve(&mat(2,&[0.,2.,1.,3.]),&[8.,14.]).unwrap();
    near(x[0],2.); near(x[1],4.);
}
#[test]
fn solve_small_scale() {
    let x=solve(&mat(2,&[1e-200,0.,0.,2e-200]),&[3e-200,8e-200]).unwrap();
    near(x[0],3.); near(x[1],4.);
}
#[test]
fn solve_singular() {
    assert_eq!(solve(&mat(2,&[1.,2.,2.,4.]),&[3.,6.]),Err(ComputeError::Singular));
    assert_eq!(solve(&mat(1,&[0.]),&[0.]),Err(ComputeError::Singular));
}
#[test]
fn solve_invalid() {
    assert_eq!(solve(&mat(1,&[1.]),&[]),Err(ComputeError::LengthMismatch));
    assert_eq!(solve(&mat(1,&[1.]),&[f64::INFINITY]),Err(ComputeError::NonFinite));
    assert_eq!(solve(&Matrix::new(1,2,vec![1.,2.]).unwrap(),&[1.]),Err(ComputeError::LengthMismatch));
}
#[test]
fn cholesky_reconstruction() {
    let a=mat(3,&[4.,12.,-16.,12.,37.,-43.,-16.,-43.,98.]);
    let l=cholesky(&a).unwrap();
    assert_eq!(l.values(),&[2.,0.,0.,6.,1.,0.,-8.,5.,3.]);
    let reconstructed=l.multiply(&l.transpose()).unwrap();
    for (&x,&y) in reconstructed.values().iter().zip(a.values()) {near(x,y);}
}
#[test]
fn cholesky_rejections() {
    assert_eq!(cholesky(&mat(2,&[2.,1.,0.,2.])),Err(ComputeError::NotSymmetric));
    assert_eq!(cholesky(&mat(2,&[1.,2.,2.,1.])),Err(ComputeError::NotPositiveDefinite));
    assert_eq!(cholesky(&mat(1,&[0.])),Err(ComputeError::NotPositiveDefinite));
    assert_eq!(cholesky(&Matrix::new(1,2,vec![1.,2.]).unwrap()),Err(ComputeError::LengthMismatch));
}

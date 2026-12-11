//! Opt-in x86 scientific routing; feature detection is not instruction proof.
use crate::{dot, dot_lanes_width, ComputeError, LaneWidth};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum X86Path {
    Scalar,
    FourLaneCandidate,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct X86Profile {
    pub x86: bool,
    pub avx_runtime: bool,
    pub avx_compiled: bool,
    pub avx2_runtime: bool,
    pub avx2_compiled: bool,
}

impl X86Profile {
    /// Both AVX and AVX2 have four Float64 lanes in a 256-bit register.
    /// The software candidate is identical; AVX2 is not a separate speed tier.
    pub fn preferred_path(self) -> X86Path {
        if self.x86 && self.avx_runtime && self.avx_compiled {
            X86Path::FourLaneCandidate
        } else {
            X86Path::Scalar
        }
    }
}

pub fn profile() -> X86Profile {
    #[cfg(any(target_arch = "x86", target_arch = "x86_64"))]
    {
        X86Profile {
            x86: true,
            avx_runtime: std::is_x86_feature_detected!("avx"),
            avx_compiled: cfg!(target_feature = "avx"),
            avx2_runtime: std::is_x86_feature_detected!("avx2"),
            avx2_compiled: cfg!(target_feature = "avx2"),
        }
    }
    #[cfg(not(any(target_arch = "x86", target_arch = "x86_64")))]
    {
        X86Profile {
            x86: false, avx_runtime: false, avx_compiled: false,
            avx2_runtime: false, avx2_compiled: false,
        }
    }
}

/// Return the actual software path and a checked, compensated dot product.
/// This does not enable CPU features or call explicit AVX intrinsics.
pub fn dot_preferred(a: &[f64], b: &[f64]) -> Result<(f64, X86Path), ComputeError> {
    let path = profile().preferred_path();
    let result = match path {
        X86Path::Scalar => dot(a, b),
        X86Path::FourLaneCandidate => dot_lanes_width(a, b, LaneWidth::Four),
    }?;
    Ok((result, path))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn policy_requires_avx_and_correct_architecture() {
        for x86 in [false, true] {
            for avx_runtime in [false, true] {
                for avx_compiled in [false, true] {
                    for avx2_runtime in [false, true] {
                        for avx2_compiled in [false, true] {
                            let profile = X86Profile { x86, avx_runtime, avx_compiled,
                                                       avx2_runtime, avx2_compiled };
                            let expected = if x86 && avx_runtime && avx_compiled {
                                X86Path::FourLaneCandidate
                            } else {
                                X86Path::Scalar
                            };
                            assert_eq!(profile.preferred_path(), expected);
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn actual_vector_route_preserves_numeric_contract() {
        let a = [1e16, 1.0, -1e16, 3.0, 2.0];
        let b = [1.0; 5];
        let (value, path) = dot_preferred(&a, &b).unwrap();
        assert_eq!(value, 6.0);
        assert_eq!(path, profile().preferred_path());
        assert_eq!(dot_preferred(&[], &[]), Err(ComputeError::Empty));
        assert_eq!(dot_preferred(&[f64::NAN], &[1.0]), Err(ComputeError::NonFinite));
        assert_eq!(dot_preferred(&[f64::MAX], &[2.0]), Err(ComputeError::NonFinite));
        assert_eq!(dot_preferred(&[1.0], &[1.0, 2.0]), Err(ComputeError::LengthMismatch));
    }

    #[test]
    fn detected_profile_matches_target() {
        let detected = profile();
        assert_eq!(detected.x86, cfg!(any(target_arch = "x86", target_arch = "x86_64")));
        if !detected.x86 {
            assert!(!detected.avx_runtime);
            assert!(!detected.avx_compiled);
            assert!(!detected.avx2_runtime);
            assert!(!detected.avx2_compiled);
            assert_eq!(detected.preferred_path(), X86Path::Scalar);
        }
    }
}

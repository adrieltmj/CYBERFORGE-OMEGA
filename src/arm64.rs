//! Opt-in ARM64 scientific routing. Software staging is not hardware proof.
use crate::{dot, dot_lanes_width, ComputeError, LaneWidth};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Arm64Path {
    Scalar,
    TwoLaneCandidate,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Arm64Profile {
    pub aarch64: bool,
    pub neon_runtime: bool,
    pub neon_compiled: bool,
}

impl Arm64Profile {
    /// Select a portable two-product block only when all conditions hold.
    pub fn preferred_path(self) -> Arm64Path {
        if self.aarch64 && self.neon_runtime && self.neon_compiled {
            Arm64Path::TwoLaneCandidate
        } else {
            Arm64Path::Scalar
        }
    }
}

pub fn profile() -> Arm64Profile {
    #[cfg(target_arch = "aarch64")]
    {
        Arm64Profile {
            aarch64: true,
            neon_runtime: std::arch::is_aarch64_feature_detected!("neon"),
            neon_compiled: cfg!(target_feature = "neon"),
        }
    }
    #[cfg(not(target_arch = "aarch64"))]
    {
        Arm64Profile { aarch64: false, neon_runtime: false, neon_compiled: false }
    }
}

/// Return the numerical result and the actual software route selected.
/// Uses safe portable arithmetic, not explicit NEON intrinsics.
pub fn dot_preferred(a: &[f64], b: &[f64]) -> Result<(f64, Arm64Path), ComputeError> {
    let path = profile().preferred_path();
    let result = match path {
        Arm64Path::Scalar => dot(a, b),
        Arm64Path::TwoLaneCandidate => dot_lanes_width(a, b, LaneWidth::Two),
    }?;
    Ok((result, path))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn policy_requires_all_three_conditions() {
        for aarch64 in [false, true] {
            for neon_runtime in [false, true] {
                for neon_compiled in [false, true] {
                    let selected = Arm64Profile { aarch64, neon_runtime, neon_compiled }.preferred_path();
                    let expected = if aarch64 && neon_runtime && neon_compiled {
                        Arm64Path::TwoLaneCandidate
                    } else {
                        Arm64Path::Scalar
                    };
                    assert_eq!(selected, expected);
                }
            }
        }
    }

    #[test]
    fn actual_route_preserves_numeric_result() {
        let a = [1e16, 1.0, -1e16, 3.0, 2.0];
        let b = [1.0; 5];
        let (value, path) = dot_preferred(&a, &b).unwrap();
        assert_eq!(value, 6.0);
        assert_eq!(path, profile().preferred_path());
        assert_eq!(dot_preferred(&[f64::MAX], &[2.0]), Err(ComputeError::NonFinite));
        assert_eq!(dot_preferred(&[1.0], &[1.0, 2.0]), Err(ComputeError::LengthMismatch));
    }

    #[test]
    fn detected_profile_matches_target() {
        let detected = profile();
        assert_eq!(detected.aarch64, cfg!(target_arch = "aarch64"));
        if !detected.aarch64 {
            assert!(!detected.neon_runtime);
            assert!(!detected.neon_compiled);
            assert_eq!(detected.preferred_path(), Arm64Path::Scalar);
        }
    }
}

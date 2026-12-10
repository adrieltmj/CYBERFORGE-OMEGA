//! Scientific CPU feature inventory; not proof of vectorized kernel execution.
#![forbid(unsafe_code)]

#[cfg(any(target_arch = "x86", target_arch = "x86_64", target_arch = "aarch64"))]
fn feature(name: &str, runtime: bool, compiled: bool) {
    println!("{name}: runtime_available={runtime}, compile_target_enabled={compiled}");
}

#[cfg(any(target_arch = "x86", target_arch = "x86_64"))]
fn inventory() {
    feature("sse2", std::is_x86_feature_detected!("sse2"), cfg!(target_feature = "sse2"));
    feature("avx", std::is_x86_feature_detected!("avx"), cfg!(target_feature = "avx"));
    feature("avx2", std::is_x86_feature_detected!("avx2"), cfg!(target_feature = "avx2"));
    feature("fma", std::is_x86_feature_detected!("fma"), cfg!(target_feature = "fma"));
    feature("avx512f", std::is_x86_feature_detected!("avx512f"), cfg!(target_feature = "avx512f"));
}

#[cfg(target_arch = "aarch64")]
fn inventory() {
    feature("neon", std::arch::is_aarch64_feature_detected!("neon"), cfg!(target_feature = "neon"));
}

#[cfg(not(any(target_arch = "x86", target_arch = "x86_64", target_arch = "aarch64")))]
fn inventory() {
    println!("feature_inventory=unsupported_architecture");
}

fn main() {
    println!("architecture={}", std::env::consts::ARCH);
    println!("os={}", std::env::consts::OS);
    inventory();
    println!("kernel_vectorization_verified=false");
    println!("instruction_execution_verified=false");
}

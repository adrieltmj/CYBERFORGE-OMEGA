# OMEGA for Android ARM64 / Termux

This candidate inherits the desktop-validated Windows fix. It is an Android command-line kernel and Python browser studio, not an APK. Cross-compilation for aarch64-linux-android with Android API 26 verifies build compatibility only, not on-device runtime behavior.

## Native build on Termux

Use an up-to-date Termux installation and the private Termux home directory (not shared storage). Android must support 64-bit ARM execution. Check with `uname -m` and `getprop ro.product.cpu.abilist`.

```sh
pkg update
pkg install git python rust
cd "$HOME"
git clone --branch validation/omega-android-arm64 --single-branch https://github.com/adrieltmj/CYBERFORGE-OMEGA.git omega-android
cd omega-android
python tools/validate_platform.py --report validation-android.json
python tools/release_gate.py validation-android.json target/release/cyberforge-omega --commit "$(git rev-parse HEAD)"
```

Use a new report name for repeated validations. Optional CUDA and PyTorch tests may skip; they must not be described as passed. Termux toolchain behavior and device/browser integration require actual tests.

## Prebuilt CLI

The Android cross-build workflow publishes an ARM64 Android PIE executable, SHA256SUMS and build-info.txt. Verify the SHA-256 from the extracted artifact before copying the executable into the checkout's target/release directory. Do not use the desktop Linux binary on Android. The executable must be in Termux private storage, marked executable, and paired with the source revision in build-info.txt. The prebuilt CLI avoids local Rust compilation for launching the studio, but the full native release validator will rebuild and test it.

```sh
./target/release/cyberforge-omega stats 1 2 3
./target/release/cyberforge-omega matmul 1 1 1 2 3
python python/omega_control.py --port 8765 --next-port
```

Open the loopback URL printed by the server in the Android browser. Keep Termux running. Do not expose the local control bus on a public interface. No APK, JNI bridge, Android GPU acceleration, or physical-device validation is claimed.

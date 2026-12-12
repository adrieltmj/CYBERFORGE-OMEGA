# OMEGA native Android installation candidate

Android ARM64 APK project based on the successfully validated portable candidate. Logo is a compressed 128x128 derivative of the supplied generated OMEGA image, installed as launcher icon and startup screen. STUDIO runs in a restricted WebView, with embedded CPython via Chaquopy 16.1, local SQLite in private app storage and the cross-compiled Rust executable packaged in native libraries. A random HttpOnly session cookie gates loopback requests in addition to existing origin checks. The APK is built with Android API 35, min API 26 and target API 34. Embedded worker count is capped at one; native CLI execution, hardware-specific features, external integrations and actual Android runtime are not verified by the assembly/signature checks. No Termux installation needed for the intended embedded runtime. The first candidate is debug-signed for sideload testing, not a Play Store release; a stable private release keystore is required before production distribution/upgrades. No secrets committed. Actual tablet installation and functionality are required before release certification.

## SDK setup fix

Run 48941763444 stopped before Rust or Gradle compilation with exit 127: sdkmanager not found. The next workflow explicitly provisions the Android command-line tools, resolves sdkmanager from PATH or the SDK directory, installs and checks API 35 and build tools, and falls back to the installed SDK NDK directories. All original APK assembly, signature and package checks remain required. No APK availability is asserted until a successful artifact upload.

## Rust lockfile correction

Run 48942127337 passed Android SDK and NDK setup but stopped at Cargo exit 101 because Cargo.lock was absent. Match the validated Android portable workflow: generate Cargo.lock offline only if absent, verify it is nonempty, then retain the locked offline release build. Verify the native executable exists before staging. No runtime features removed or build checks bypassed. APK assembly and signature remain pending.

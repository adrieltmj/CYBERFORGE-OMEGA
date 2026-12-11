# OMEGA Studio finalization — V6 to V8

V6: TITAN reports host CPU deltas, memory available/total, readable CPU/SoC thermal sensors, minimum readable battery capacity and the first supported DRM gpu_busy_percent device. The host sampler caches data for three seconds. Values are null when unavailable. Process CPU and RAM remain separate. Linux/Termux permissions and hardware determine availability; Windows and macOS host sensor backends, NVIDIA telemetry and Android GPU counters are not implemented by this sysfs sampler.

V7: Auto, Economy and Normal rendering profiles are available. Rendering and polling slow during measured high load, active calculation, high temperature or low battery in Auto. Economy always uses the reduced rate. The policy changes UI frequency only, not solver accuracy, OS governor, hardware clocks or power limits. It does not measure watts or guarantee energy savings. User motion settings remain respected.

Workspace: three named local profiles save sizes, closed/collapsed states, floating coordinates, open tabs and within-zone order. Restore is explicit. Desktop drag handles reorder within the current zone; existing arrows offer touch/keyboard fallback. Arbitrary cross-zone docking and OS-native windows are not claimed.

V8: the V5 Chromium failure came from waitForFunction requiring eval under the deliberately strict CSP. Locator-based waiting replaces it without changing security headers. Added sensor fixture tests and browser tests for energy selection, saved profiles and existing physical inspection. The final workflow covers Linux, Windows, macOS, Chromium interaction and Android ARM64 cross-compilation. It triggers on a push to validation/omega-studio-final (or dispatch where available), not on the development branch. When compilation is authorized, create the validation branch and push a commit to it. Review all job logs and retain artifacts. Android native execution, real GPU sensors and optional PyTorch/CUDA must still be verified on suitable devices. No industrial certification or release is claimed. Main remains unchanged.

The finalization changes are committed but the consolidated compilation is deliberately deferred.

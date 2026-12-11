# Final correction and qualification notes

Previous validation run 48852874322 at ef5796b5bdfb4904cee7e121e8edfee6dcb3cd91: Linux, macOS and Android cross-build succeeded; the browser job failed after legacy workspace tests passed. Chromium blocked Playwright waitForFunction's string evaluation under the production CSP. Replace five polling functions with native locator waits plus exact assertions. Preserve the CSP and add an explicit regression assertion against unsafe-eval. No production security relaxation.

Reconcile validation/omega-power-checkpoint (e3350fa20dcaf7347260da4af577839cbe331807) as a second parent. Its Oracle test file is already identical to the candidate; preserve both historic advanced-docking branch triggers and the current workflow name. All cumulative source changes are retained. Do not publish main or a release until new validation results have been checked.

## Physical qualification still required
- On Android ARM64, extract the matching verified archive under private Termux home. Run `python launch.py --verify-only`, then `python launch.py --atelier --no-browser` and open the printed loopback URL. Run the actual native binary `target/release/cyberforge-omega stats 1 2 3` and verify mean 2. Check navigation, a prepared and executed scientific plan, and persistence after a controlled restart. A cross-build and archive smoke check are not device runtime evidence.
- To measure real CPU behavior, use the bundled reference benchmark `python python/omega_benchmark.py --repeats 3` on an idle, adequately cooled supported host. Save the output and identify the exact archive revision. This is a small reference suite, not a maximum throughput or sustained load certification.
- For an optional CUDA/compatible PyTorch device, inspect /api/gpu/capabilities and use the existing explicit GPU benchmark API only when the resource policy admits work. Record device, precision, elapsed measurements and verification outcome. No CUDA runtime is required for the ordinary CPU mode. GPU unavailable is not a successful hardware test.
- Review /api/autotune and /api/diagnostics on the real device, recording available sensors, power source, profile and admission decisions. Missing temperature or battery readings remain unknown; do not bypass thermal safeguards or deliberately overheat the device. Energy efficiency requires external or reliable hardware measurements.

Physical GPU, real Android runtime, sustained performance, thermal behavior and energy consumption are not certified by hosted CI. No claim of unlimited physical computing capacity.

# 02 / 60 — OMEGA THERMAL INTELLIGENCE

Cumulative development after EXTREME ENERGY. No compilation, test execution or benchmark during intermediate milestones.

The thermal governor consumes the existing observed maximum CPU/SoC temperature. It keeps at most 16 observations over 60 seconds, separated by at least three seconds. With at least three observations spanning six seconds, a least-squares trend is calculated in degrees Celsius per minute and extrapolated 20 seconds. This is an indicative linear heuristic, not a physical thermal model or guaranteed prediction. Sensor topology, workload changes and hardware-specific thermal limits can affect accuracy.

## Admission policy

- At 72 C: at most performance profile.
- At 78 C: eco profile.
- Rising slope of at least 0.1 C/s with projected temperature at least 78 C: at most balanced, even below the warning threshold.
- At 82 C: latch a pause of automatic plan admission, campaigns and streaming calculations.
- Recovery requires three distinct fresh observations at or below 70 C. Missing readings or a long observation gap reset the recovery counter; missing readings do not clear an existing latch.
- If no CPU/SoC reading exists, cap the automatic profile at balanced; do not invent a temperature or trend. This may limit performance on restricted Android, Windows or macOS hosts.
- After latch release the existing governor still increases power gradually.

The policy is composed with the existing memory, energy and CPU caps. The UI displays the current measured temperature, trend, projection and pause state where available. GET /api/thermal and /api/live expose the read-only diagnostics. No new background polling service, driver access, frequency modification, fan control or forced solver interruption. Manual and legacy execution contracts remain unchanged. The pause operates at automatic admission and between work units; real OS/firmware protection is still required.

Tests have been prepared for slope prediction, missing data, bounded history, cooldown hysteresis, policy integration and API. The previous auto-tune regression fixtures now supply a measured temperature and account for the additional cooldown. Runtime behavior and real thermal benefit have not yet been verified. Next milestone: 03 / 60 CPU EXTREME.

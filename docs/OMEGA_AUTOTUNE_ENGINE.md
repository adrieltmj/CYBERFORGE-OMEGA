# OMEGA ADAPTIVE AUTO-TUNING ENGINE

The local server performs a hardware diagnosis at creation, without launching a benchmark, importing PyTorch or making any network request. It measures accessible logical CPU capacity, process affinity when supported, cgroup v2 quota and memory limits when visible, system memory on Linux/Android and Windows, and available thermal/battery/CPU sensors from the existing hardware sampler. On other platforms, unavailable measurements remain unknown. No hardware identifiers are transmitted.

## Automatic capacity and pressure policy

Four profiles: eco, balanced, performance and workstation. Limits are respectively 1, 2, 3 and 4 CPU worker processes before affinity and memory caps, 250/100/65/40 ms maximum drawing interval (minimum spacing between animation redraws), canvas pixel ratio 1/1.25/1.5/2, and 5000/2500/1500/1500 ms telemetry intervals. User graphical preferences and browser-reported low capacity can further reduce drawing load. The scheduler never increases the existing four-worker ceiling. The policy reserves one effective CPU when possible and uses a conservative free-memory allowance; these are admission heuristics, not operating-system quotas or guarantees of memory usage.

Host memory, CPU pressure, temperature and battery can reduce the profile. With low battery (20% or less), critical memory pressure, high CPU utilization or high reported CPU/SoC temperature, the policy selects eco. Sensor observations are cached for three seconds. Downgrades are immediate on the next fresh observation; upgrades require three consecutive higher-target observations and occur one level at a time. Sampling happens when telemetry is requested or when an adaptive execution is requested, not in an always-running background thread.

## Execution and compatibility

GET /api/autotune and /api/live expose the active policy, measured signals, reasons and last selected adaptive execution route. POST /api/plan/auto accepts a plan and auto or serial mode. Studio's normal Run button uses the adaptive endpoint. Eligible independent CPU batches of at least eight credits may use the existing process scheduler; small plans, non-allowlisted operations and observer-dependent operations retain the existing serial executor. The scientific parameters, numerical precision, report format and configured plan credit limit are unchanged. Explicit GPU operations, manual parallel requests and the persistent task queue retain their existing behavior. No automatic GPU benchmark, training, overclocking, system settings change, or automatic retry of a failed execution.

The index graphical preferences offer an automatic default on new installs; existing saved choices are respected as additional caps. The live cockpit adapts render intervals and canvas resolution, honors reduced-motion settings, and slows polling under pressure. Workbench exposes an explicit sequential mode. No change to scientific accuracy is made to improve UI speed.

## Validation status

Unit and integration tests have been authored for profile classification, pressure response, recovery hysteresis, cgroup nesting, snapshot isolation, execution routing and local API compatibility. No compilation or runtime tests have been executed in this development increment. Android multiprocessing, macOS sensors, real thermal behavior, battery savings and performance improvements require device validation. This is a deterministic adaptive governor, not a trained machine-learning model or a general OS resource manager.

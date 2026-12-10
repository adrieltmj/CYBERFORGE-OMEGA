# Scientific increment 0.67 — integration candidate

Adds bounded Householder QR least squares and integrates the previously standalone piecewise-linear interpolation into the immutable NEWTON registry, resource policy, and catalogue. ATLAS discovers both operations through the existing catalogue API; no new routes, dependencies, or permissions.

Least squares: at most 128 rows, 32 columns, full column rank required. Inputs are bounded finite real numbers. The residual is a numerical diagnostic, not a certified error bound. Interpolation supports at most 128 samples and 256 query points; no extrapolation. The integral is exact for the piecewise-linear interpolant up to floating-point rounding, not the underlying unknown function. Credits (8 and 3) are administrative weights, not CPU or RAM estimates.

The previous QR unit tests were rerun locally; the new integration tests are supplied but require execution against the full checkout before release. No GitHub Actions dispatch or main-branch change is included. No Android, GPU, browser integration or high-performance claims.

Run: python -m unittest discover -s python -p "test_*.py" -v

## 0.67.2 symmetric spectral solver

Cyclic Jacobi for exactly symmetric real matrices, dimensions 1–16; finite entries within ±1e6. At most 64 sweeps, normalized convergence threshold, ascending eigenvalues and eigenvectors stored by column. Reports maximum elementwise scaled residual and orthogonality error. Rejects nonconvergence. Repeated eigenvalues do not imply unique eigenvectors. No SVD, general nonsymmetric eigensolver, or hardware acceleration yet.

Local targeted validation: eight unit tests and 150 seeded symmetric matrices of dimensions 2–16 compared against numpy.linalg.eigvalsh (seed 67). Largest observed absolute eigenvalue error 9.769962616701378e-15; scaled residuals and orthogonality errors below 1e-12 on these examples. NumPy is only a reference in the local test, not a runtime dependency. Integrated into catalogue and fixed policy (8 credits). Full checkout and CI validation still pending.

## 0.67.3 compact numerical SVD

One-sided Jacobi rotations, for rectangular real matrices up to 16 by 16, finite entries within +/-1e6. Supports nonzero scales at least 1e-150 and zero matrices. At most 80 sweeps; returns retained singular triplets sorted descending, with numerical rank and relative rank cutoff (16 machine epsilons times maximum dimension times largest singular value). U has m rows and rank columns, Vt has rank rows and n columns. No complete null-space basis. Reconstruction and orthogonality diagnostics must pass the implemented tolerances. This is not a certified accuracy bound. Registered operation compact_svd, 8 fixed credits.

Local validation: 8 unit tests and 180 seeded comparisons against numpy.linalg.svd (seed 673, random shapes 1–16, including dependent columns). Maximum absolute retained singular value error 9.769962616701378e-15, maximum scaled reconstruction residual 8.1601392309949e-15, maximum orthogonality error 5.567676311310499e-14. NumPy is a test reference only. Full integrated suite and CI remain pending. No pseudoinverse or accelerated backend in this increment.

## 0.67.4–0.68 numerical inverse and optimization

Truncated Moore-Penrose pseudoinverse and condition diagnostics reuse compact SVD; rank-deficient matrices have no finite reported full condition number. Conjugate-gradient quadratic minimization accepts symmetric numerically positive-definite matrices up to 16 by 16, bounded inputs, at most 128 iterations, and relative residual tolerance from 1e-12 to 1e-3. It reports convergence rather than promising it. All three registered operations cost 8 fixed credits. These are bounded scientific reference implementations, not accelerated production solvers.

Local targeted unit suite rerun: 33/33 (9 new). Full checkout integration and CI remain pending.

## 0.69.1 bounded parallel SVD batches

TITAN runs up to four independent compact SVD jobs in stable input order. The default is serial; requesting multiple workers opts into a local spawn-based process pool, bounded by available CPUs, job count and a maximum of four processes. Invalid numeric budgets are rejected before dispatch; solver-level errors are isolated per job. Backend failures are surfaced, not silently hidden. The worker limit is not a measurement of actual simultaneous CPU usage. No speedup, distributed computing, Android support or GPU acceleration is claimed. Fixed registry cost: 8 credits (existing policy maximum, not a measured runtime estimate).

Local targeted suite: 40/40, including 7 new parallel tests and an actual two-worker process pool comparison against serial results. Full checkout integration and CI remain pending.

## 0.70.1 optional NumPy CPU backend

TITAN exposes hpc_matmul with explicit Python or optional NumPy float64 matrix multiplication (maximum 64 by 64 inputs, 8 fixed credits). The default Python backend needs no extra package; selecting an unavailable NumPy backend fails explicitly. Existing plan size, report size and transfer limits still apply. Benchmarking stays separate from the deterministic plan operation registry. No SIMD implementation or GPU claim.

Reproduce: python python/omega_hpc.py --size 64 --repeats 7. Local x86_64 Python 3.13.5 test: 7/7 unit tests passed; median Python 12.921288 ms and NumPy 1.156203 ms, maximum absolute difference 0 for this deterministic binary-fraction fixture. About 11.2x on this run only, not a universal speedup or general floating-point accuracy guarantee. Includes input conversion and output conversion, excludes comparison and warmup. Full checkout integration, native Android and CI remain pending.

## 0.70.2 optional in-process Rust backend

The existing PyO3 extension's matmul is available through hpc_matmul(..., backend='rust-native'), without spawning the CLI or changing the scientific registry. Inputs retain the 64-by-64 budget and finite numeric checks. Missing extension or invalid native output raises an explicit error. CPU comparisons now report Python, NumPy and Rust native availability separately. The Rust kernel and extension build are unchanged. No new required package.

Build optional extension: python -m pip install ./bindings/python. Then run python python/omega_hpc.py --size 64 --repeats 7. Local adapter validation: 5 tests passed, 1 skipped because omega_native is not installed. Routing tests are included but not yet executed. Rust compilation, native performance and full integration/CI remain unverified; no native speedup claimed.

## 0.70.4 candidate: deterministic CPU backend routing

The optional hpc_matmul backend='auto' selects Python for workloads under 4096 scalar multiply terms, otherwise prefers installed NumPy, then installed Rust-native, then Python. This fixed heuristic is not a performance guarantee. Explicit backends and the default Python path are unchanged. The selected backend is reported; runtime backend failures are not hidden. Existing plan and report bounds apply. No extra dependency, no GPU or SIMD claim. SIMD milestone 0.70.3 is deferred until a Rust toolchain is available.

Local targeted validation: 19 tests run, 18 passed, one skipped (native extension unavailable), including six new routing tests. The native path is mocked in routing tests. Full checkout and CI remain pending.

## 0.70.5 candidate: optional explicit PyTorch CPU and CUDA

The existing hpc_matmul operation accepts 'torch-cpu' and 'cuda' in addition to the previous choices. Both use float64, bounded matrix inputs, inference without gradients and finite output/shape validation. PyTorch is optional and loaded only upon explicit tensor backend use. Automatic routing remains CPU-only. CUDA availability is reported separately from CPU availability; unavailable requested backends fail explicitly. No automatic GPU allocation or GPU speedup claim. The existing CPU benchmark is unchanged.

Targeted local validation: 26 tests run, 24 passed, two skipped (native Rust extension and CUDA unavailable). Actual PyTorch 2.10.0 CPU matrix multiplication matches the Python reference on the test matrices. CUDA dispatch and unavailable behavior were tested with mocks, not GPU hardware. Full suite, CI and Android compatibility remain pending. The earlier SIMD milestone is still pending.

## 0.70.5 candidate maintenance

The local server accepts --port 0 for OS-selected loopback ports, and retains the ten-port retry bound. The server reports the current development candidate version 0.70.5; this is not a main-branch release and does not change the Rust package or report schema versions. Missing optional shared libraries and CUDA driver discovery failures no longer block the CPU fallback. All HPC output shapes and finite numeric values are checked. Explicit backend errors remain visible. Four Rust CLI integration cases skip locally only if the binary is absent; GitHub Actions or OMEGA_REQUIRE_RUST=1 treats absence as failure. Input-validation tests are not skipped.

Local targeted tests: 35 run, 33 passed, two skipped for unavailable Rust extension/CUDA. Includes nine new regressions and actual loopback socket binding. Full server integration, full checkout test suite, Rust CLI and Android verification remain pending.

## 0.70.6 candidate: bounded packed workspace

TITAN adds blocked_matmul (8 fixed credits). Inputs up to 64 by 64; an adjustable 8–32768 byte packed float array budget must hold at least one column. One buffer is reused across column blocks. The logical packed payload is reported, not process RSS or total memory; input lists, result lists, interpreter objects and report serialization are excluded. No full transposition or additional full operand copies inside this operation. Compensated dot products use math.fsum. Existing plan and report limits remain. No speed or total RAM reduction measured.

Targeted local tests: 8 passed, including 80 deterministic comparisons to math.fsum reference, maximal shape, cancellation and budget checks. Registry/catalogue integration, full test suite and CI not executed in this increment. Candidate server version 0.70.6; main and native package versions unchanged. SIMD and native GPU verification remain pending.

## 0.70.6 maintenance: accelerator validation and lane-staged candidate

Adds opt-in Rust dot_lanes and Matrix::multiply_lanes, exposed as omega_native.matmul_lanes. Four independent product calculations precede ordered Neumaier reduction; scalar semantics and bounds are preserved by design. No unsafe code or new dependencies. This is a compiler-vectorization candidate, not a verified explicit SIMD implementation. No change to default HPC routing. Three new Rust tests and one PyO3 integration test are written but not run: no Rust compiler or installed native module in the current environment. Compile and inspect generated assembly before claiming SIMD; validate separately on x86 and ARM. No GPU execution or speedup claim.

Run python python/omega_accelerator_check.py for an independent rectangular fixture across native Rust, lane candidate, PyTorch CPU and CUDA. Unavailable is not verified; failed numeric checks yield nonzero exit. Four diagnostic tests passed locally (including mocked native routing); actual PyTorch 2.10.0+cpu matched the reference exactly on the fixture. Rust and CUDA were unavailable. The diagnostic cannot establish SIMD instruction generation. No CI dispatch or main merge performed.

## 0.70.7 candidate: reproducible end-to-end accelerator benchmarks

Use python python/omega_hpc_benchmark.py --size 64 --repeats 5 --trace-memory. Optional explicit --backends accepts python, python-blocked, numpy, rust-native, rust-lanes, torch-cpu, cuda. CUDA is not selected by default. Warm-up and per-result numerical validation use an independent math.fsum reference with absolute tolerance 1e-10 and relative tolerance 1e-12; timings exclude reference verification and trace runs. Failed and unavailable are distinct; all_requested_verified is false if any backend is unavailable. Python tracemalloc reports traced allocations only, not RSS, untracked native memory or VRAM. Packed buffer bytes are separately reported. No speed guarantees.

Local Python 3.13.5 x86_64: six new tests passed. One 64x64 run, five repetitions: Python 14.396 ms, blocked Python 20.422 ms, NumPy 1.258 ms, PyTorch CPU 1.889 ms median. Traced peaks respectively 238744, 131120, 235088, 203120 bytes. Maximum absolute discrepancy 1.7764e-15. Rust-native and rust-lanes unavailable; CUDA not selected or tested. These measurements apply only to the test environment, not NEXORA. Candidate server version 0.70.7; no CI dispatch, main merge, or full release verification.

## 0.70.8 candidate: portable runtime readiness

Run python python/omega_platform_check.py --strict to verify SQLite file creation/readback and local IPv4 ephemeral port binding. Reports Python, OS, architecture and Android API when exposed by the interpreter. A detected Rust executable is not a verified execution. No optional packages, network access outside loopback, or installs. This probe is not full-application or platform certification. The manually triggered release CI matrix for Linux, Windows and macOS includes the strict readiness check; Android/NEXORA remains a manual check.

Local validation: Python 3.13.5, Linux x86_64, five tests passed (including actual SQLite and loopback checks), strict command exit 0. Rust CLI absent. No Windows, macOS, Android or GPU hardware tests; full application and CI not executed. Server candidate version updated to 0.70.8; main and Rust package versions unchanged.

Launch after the readiness check: python python/omega_control.py --port 0 (or python3 on installations using that command; py -3 on Windows with the Python launcher). Keep the server bound to loopback and use the exact address displayed.

## 0.71.0 candidate: canonical sparse CSR engine

Adds sparse_encode and sparse_matvec to TITAN (8 credits each). Maximum 128 rows/columns and 2048 nonzeros; values bounded to +/-1e6. Canonical CSR has sorted unique column indices per row, no explicitly stored zeros, and monotone row pointers. Matrix-vector multiplication uses math.fsum without dense reconstruction. Storage figures assume packed float64 and 32-bit indices/pointers; they are theoretical payload bytes, not measured Python RSS, JSON size or actual list allocation. Existing workbench JSON and transfer limits remain; large dense inputs and transfers may be rejected. No native or GPU sparse acceleration yet.

Local Python 3.13.5 validation: 8 standalone tests passed, including 100 seeded dense-reference comparisons. Full registry integration, application and CI not executed. Server candidate version 0.71.0, main and native package versions unchanged.

## 0.72.0 candidate: bounded tensor operations

Adds tensor_permute (4 credits) and single-axis tensor_contract (8 credits) to TITAN. Row-major flattened values with explicit shapes; rank 1–4 inputs, up to 1024 elements, dimensions 1–128, bounded finite values +/-1e6, up to 65536 contraction terms. Scalar output represented as empty shape and one value. Ordered output axes are uncontracted left axes followed by uncontracted right axes. Existing report and transfer budgets remain. No broadcasting, automatic differentiation or native/GPU tensor acceleration in this increment.

Eight standalone unit tests executed locally and passed, including 80 seeded dense-reference comparisons. Source and test blob hashes verified after upload before branch publication. Full registry integration, application, CI and mobile validation not executed. Candidate server version 0.72.0; native package and main unchanged.

## 0.73.0 candidate: multivariate statistics and probability

Adds multivariate_stats (8 credits), normal_probability (2), and wilson_interval (2). Supports up to 128 observations and 16 variables, population or sample covariance, scaled Pearson correlation with null for constant columns. Normal PDF and both tails use erfc for the tails; extreme probabilities can underflow. Wilson intervals are approximate for independent identically distributed binomial trials (up to one million), not general inference. Float64 covariance can underflow at very small scales. No additional mandatory dependency.

Seven local standalone tests passed, including 60 seeded datasets compared against Python statistics.covariance and statistics.correlation, and normal distribution and interval reference cases. Full application integration and CI not executed. Candidate server version 0.73.0; main and native package versions unchanged.

## 0.74.0 candidate: bounded scientific simulation

Adds logistic_growth and monte_carlo_integral to COSMOS (8 credits each). Fixed-step RK4 for normalized logistic growth with analytic reference, rate*dt <= 0.25, up to 4096 steps and 128 reported samples. Monte Carlo integrates a polynomial on [0,1] with up to 16 coefficients and 16384 seeded uniform draws; Welford variance and standard error, analytic integral for comparison. Standard error estimates sampling variability, not a guaranteed error bound. No arbitrary equation execution, extra dependencies, or general-purpose solver. Extremely small floating point values may underflow.

Eight standalone unit tests passed locally including 20 seeded Monte Carlo comparisons with the Python statistics library. Example logistic growth initial 0.1, rate 1, dt 0.1, 100 steps: maximum sampled absolute error 1.1431337132439268e-7. Example integral x^2 with 4096 samples, seed 74: estimate 0.3397169142465061, reference 1/3, standard error 0.0046410422865763076. Full application integration and CI not executed. Candidate server version 0.74.0; main and Rust package versions unchanged.

## 0.75.0 candidate: regularized scientific regression

Adds ridge_evaluate to PROMETHEUS (8 credits), fitting an unpenalized intercept and L2-penalized weights with augmented Householder QR. 2–112 training observations, 1–128 evaluation observations, up to 8 features, alpha in [1e-6,1e6]. Reports weights, predictions, MAE, RMSE, R2 (null for constant targets) and a training-mean baseline. Test targets are not used for fitting. Caller must supply genuinely independent datasets; no automatic normalization, cross-validation, hyperparameter search, or model registry integration. No additional dependency.

Six standalone unit tests passed locally, including 40 seeded checks of first-order optimality, an analytical ridge solution, collinearity, regularization and evaluation-target isolation. Full application integration, CI and Android validation remain pending. Candidate server version 0.75.0; main and native package versions unchanged.

## 0.76.0 candidate: scientific model selection

Adds ridge_select (32 fixed credits). Seeded balanced shuffled K-fold cross-validation (2–5 folds), up to 6 distinct positive ridge alphas, pooled out-of-fold RMSE selection, deterministic tie-break by smaller alpha, full training refit and independent holdout evaluation. 4–112 training observations, 1–128 test observations, up to 8 features; at most 31 fits. Assumes exchangeable observations; inappropriate for time series or grouped observations without a suitable split. Caller must provide independent test data. No automatic preprocessing or general model family search. No new dependency.

Six standalone local tests passed, including deterministic folds, pooled reference, heldout target isolation and input limits. Synthetic y=2x+1, 11 training and 2 test rows: selected alpha 0.01, CV RMSE 0.0011446907006340335, test RMSE 0.0013665390762958697; illustrative, not general performance. Full registry/application integration and CI not executed. Candidate server version 0.76.0; main and native package versions unchanged.

## 0.77.0 candidate: advanced bounded polynomial solvers

Adds adaptive_integral and polynomial_minimize to NEWTON (8 credits each); existing polynomial_root remains unchanged. Global refinement of composite Simpson by panel doubling (up to 1024 panels), with estimated absolute error and explicit panel-limit nonconvergence. Golden-section search up to 128 iterations, interval-width stopping and endpoint comparison. Unimodality is not verified and no global minimum certificate is claimed. Floating-point cancellation and error-estimator limitations remain. Up to 16 coefficients, bounds within [-2,2], tolerance 1e-12 to 0.1. No arbitrary equation execution or new mandatory dependencies.

Eight standalone tests passed locally, including 50 seeded cubic integrals compared with analytic references. Quartic integral on [0,1] at tolerance 1e-9: 0.20000000049670535, 128 panels, estimated error 4.967053731282552e-10. Quadratic minimization (x-1)^2 on [-2,2]: x=0.9999999942041673 after 42 iterations. Full registry/application integration and CI not executed. Candidate server version 0.77.0; main and native package versions unchanged.

## 0.78.0 candidate: paired scientific experiment comparisons

Adds research_compare to ATHENA (4 credits). Compares 2–128 aligned pairs of bounded finite measurements; configurable improvement direction and absolute tie tolerance. Reports means, median improvement, sample standard deviation of paired improvements, wins/ties/losses and ordered differences. Canonical normalized JSON SHA-256 fingerprint includes inputs and options. Fingerprints detect changed content, not authorship or validity. Caller is responsible for pairing, units and experimental design. No significance testing, causal inference, automatic experiment scheduling, persistent experiment registry, or new dependency. Existing workbench report hashing and storage are unchanged.

Seven standalone local tests passed, including 60 seeded comparisons with Python statistics, fingerprint reproducibility, both improvement directions, tie boundaries, input limits and immutability. Registry and full application integration, CI and mobile tests not executed. Candidate server version 0.78.0; main and native package versions unchanged.

## 0.79.0 candidate: local scientific note retrieval

Adds knowledge_search to ATHENA (8 fixed credits). Accepts 1–32 supplied notes with id, title, text and source label, each text up to 4096 characters; total canonical UTF-8 note bytes <= 24576. Requires all distinct query terms to match title or body, with case/accent folding, capped lexical frequency scoring, title weighting and deterministic ID tie-break. Returns up to 20 hits with start excerpt, supplied source label and SHA-256 of canonical note content including metadata. No source fetching, truth/authorship verification, semantic embeddings, persistent index or automatic ingestion. Existing report search and workbench JSON limits remain unchanged.

Seven standalone local unit tests passed (accent folding, all-term matching, ranking, limits, input fingerprint, Unicode and invalid data). Source and test blobs checked against local Git hashes before publication. Full application integration, CI and mobile validation not run. Candidate server version 0.79.0; main and native package versions unchanged.

## 0.80.0 candidate: scientific laboratory consolidation

Adds explicit catalogue smoke check (python python/omega_lab_check.py) with per-operation status, verified report digests, coverage and nonzero failure exit. It runs only registered catalogue examples locally. Updates a stale test that assumed every 16-operation plan fits the credit budget; verifies admission/rejection of 4/5 ridge selection operations (32 credits each) before execution. Adds a CSR encode-to-matvec-to-dot integration test. The latter two test changes and full catalogue execution are not yet run locally because the complete application source tree is not available in the execution environment.

Local regression subset: 168 tests collected, 166 passed, 2 skipped (Rust native/CUDA unavailable); includes 5 new diagnostic unit tests using test doubles. 49 prior local source/test file hashes match the 0.79 tree by comparison. Static operation, catalogue example and resource credit sets contain the same 45 names. This is not full release certification. Full CI, Rust compilation, SIMD instruction proof, GPU hardware and Android remain pending; no CI dispatch or main merge. Candidate server version 0.80.0; Rust package and report schema unchanged.

## 0.81.0 candidate: report structural quality assurance

Adds independent validation of scientific report structure before existing checksum comparison. Checks version label, 1–16 aligned steps/results, unique step IDs, ordered result IDs, required fields and mutually exclusive success/error payloads. Does not rerun operations, certify numerical correctness, or prove authenticity. Allows historical version labels and operation names to preserve structurally compatible reports; malformed historical data will now be rejected. Report format remains unchanged.

Seven standalone tests executed locally and passed; both tested file hashes checked against the GitHub tree. Added an integration regression test for a malformed report with recomputed checksum; full workbench, store, backup and historical-data compatibility tests not executed here. Candidate server version 0.81.0; main, native package and report schema version unchanged. No CI dispatch.

## 0.82.0 candidate: memory-oriented native matrix multiplication

Adds opt-in Rust Matrix::multiply_compact using one fixed 128-element f64 column buffer and the existing compensated dot product. Default multiply and Python routing are unchanged. For a 128x128 right matrix, the temporary right-hand payload changes from 131072 bytes (full transpose) to 1024 bytes (fixed column buffer), excluding output, inputs, allocator overhead and other stack usage. This is a theoretical payload calculation, not measured RSS or speed. Five Rust regression tests added, including rectangular/max-size comparisons, cancellation, overflow, shape rejection and input preservation. An explicit bounded example compares both implementations with five timed calls each and asserts equal outputs. Run cargo test --lib matrix::tests and cargo run --release --example matrix_compact_benchmark locally.

Rust compiler unavailable in this environment; new Rust code and example have not been compiled or executed. No native speedup, SIMD instructions, or GPU performance verified. Candidate server version 0.82.0; native Cargo package and main unchanged. No CI dispatch.

## 0.83.0 candidate: explicit CPU/CUDA scientific diagnostic

Adds omega_gpu_check.py, an opt-in standalone diagnostic (not an additional workbench operation). Default torch-cpu, CUDA only explicitly requested. Square matrices 2–64, float64; configurable 96 KiB maximum logical tensor payload for two inputs and one output. CUDA free-memory snapshot checked before matrix allocation. This is not a total VRAM limit or allocation guarantee: allocator, context, library scratch buffers and concurrent usage are excluded. The existing hpc_matmul routing is unchanged. Independent math.fsum reference, absolute tolerance 1e-10 on fixed bounded fixtures. JSON status and exit codes verified=0, failed=1, unavailable=2, rejected=3.

Local Python/PyTorch CPU 2.10.0+cpu: 7 tests collected, 6 passed, 1 skipped (CUDA unavailable). Real CPU 64x64 max absolute error 2.220446049250313e-15; CUDA diagnostic returned unavailable. Memory rejection tested with a mock, not hardware. No real CUDA memory usage, performance or speedup measured. Full application integration, native Rust and CI remain pending. Candidate server version 0.83.0; main and native package unchanged.

Commands: python python/omega_gpu_check.py --size 64 ; python python/omega_gpu_check.py --backend cuda --size 64 .

## 0.84.0 candidate: persistent paired scientific research memory

Adds standalone ResearchMemory(path), with save(experiment, baseline, candidate, lower_is_better=True, tie_tolerance=0) and history(experiment). SQLite transaction serializes revision insertion. Stores validated paired measurements, comparison results, normalized input fingerprints and revision SHA-256. Latest identical inputs are idempotent; new inputs create numbered revisions. Up to 128 revisions total and 16384 bytes per payload, no automatic eviction. History checks contiguous revision numbers and payload checksums; no external anchor, authenticity guarantee, or detection of all deletions (e.g. a removed last revision). Use a dedicated local database file. Existing stores and HTTP routes unchanged; not yet included in backup, interface or catalogue.

Seven standalone tests executed locally and passed (0.041 s), including reopening SQLite, revision numbering, idempotency, isolation, capacity, corruption and missing earlier revision. Source/test/dependency hashes checked against published Git tree. Full integration and CI not executed. Candidate server version 0.84.0; main and native package unchanged.

## 0.85.0 candidate: scientific ridge feature standardization

Adds scaled_ridge_evaluate (8 credits) and optional standardize=True for ridge_select (existing 32 credits). Population feature means and standard deviations fitted on training rows only, independently within each validation fold, and refitted on full training data before holdout evaluation. Constant training features map to zero even in test data. Coefficients reported in standardized feature space. Existing unscaled default unchanged. 2–112 training rows (4 minimum for cross-validation), 128 test rows, 8 features; existing transformed numeric bounds apply and extreme extrapolation may be rejected. No guarantee of improved generalization, time-series validation or automatic deployment. No added dependency.

18 local tests passed (6 new, 12 prior ridge/selection regressions), including units invariance, fold-specific statistics, holdout isolation, constant features and invalid data. Git blob hashes of local tested files and dependencies checked before publication. Registry and full application integration, CI and mobile validation pending. Candidate server version 0.85.0; main and native package unchanged.

## 0.86.0 candidate: numeric scientific CSV import

Adds dataset_import to ATHENA (8 credits). Parses supplied UTF-8 CSV text (comma or semicolon, up to 12288 bytes, 1–128 observations and 1–8 named columns), not paths or remote sources. Finite decimal/scientific notation cells within +/-1e6; rejects missing cells, malformed records, duplicate case-insensitive headers, nonnumeric data and excess dimensions. Float conversion can round or underflow. Reports normalized rows, duplicate row count (no deletion), per-column min/max/mean/population SD, source text SHA-256 and normalized dataset SHA-256 (ordered headers/rows, normalized signed zero). Fingerprints identify content, not provenance authenticity. No persistent dataset registry, file picker, automatic imputation, XLSX import, or new dependency. Existing workbench size/reference limits unchanged.

Seven standalone unit tests executed locally and passed in 0.013 s, including 40 seeded datasets compared with standard-library statistics, UTF-8 input, limits, duplicates, malformed cells and hashes. Full workbench/HTTP integration and CI not executed. Candidate server version 0.86.0; main and native package unchanged.

## 0.87.0 candidate: scientific result visualization

Adds an inline scientific result explorer in the existing workbench. Supports dataset_import numeric column series (observation index, not time) and multivariate_stats correlation matrices with undefined cells distinguished from zero. Select a result, column or sample using native controls. Bounded to latest 64 reports and 128 supported views, 128 CSV observations, 8 CSV variables or 16 correlation variables. Uses SVG and textContent, no external library or new server routes. Fixes stale ATLAS module allowlist for ATHENA and TITAN resource preview ceiling for 32-credit ridge selection (aligns accepted per-operation range with server maximum 128). Existing calculation routing unchanged.

Five pure JavaScript core tests passed under Node.js 22.16.0 on the extracted core (series ranges, constants, null correlations, malformed data, history cap). Initial test command used incorrect argument placement and was corrected; browser DOM/rendering, API integration, full CI and Android have not been run. Candidate server version 0.87.0; main and native package unchanged. Run node studio/tests/visualization.test.cjs locally.

## 0.88.0 candidate: scientific studio CSV workspace

Adds local UTF-8 CSV picker and text entry to existing experiment workspace. Native accessible controls select delimiter, append a unique dataset_import block, or replace the plan after confirmation. Bounds: 12288 input UTF-8 bytes, 65536 serialized plan bytes, 16 plan operations. No server request or calculation until the user explicitly executes a plan; server performs authoritative data and operation validation. Existing resource and dependency previews invalidated on edits. No remote file fetching or new dependencies.

Five standalone JavaScript core tests actually executed under Node.js 22.16.0, passed (append, replace, invalid inputs, invalid plan, combined byte budget). Tests ran against an extracted core fixture, not the full HTML or browser DOM. File picker, browser rendering and server integration untested. Candidate based on the existing 0.87 commit; branch publication remains blocked by prior update_ref errors. Main and Cargo package unchanged. No CI dispatch.

## 0.89.0 candidate: portable scientific Studio source launcher

Adds explicit database selection, source/asset checks, read-only basic database schema recognition, explicit permission for a new database, automatic local port selection, check-only JSON and a no-shell launch command. Seven isolated local tests actually passed (0.014 s), including an unchanged existing SQLite file, missing assets, invalid ports and non-Studio database rejection. No full server run, backup automation, database migration, native package build or cross-platform execution performed. See PORTABLE_SCIENCE.md. Based on 0.88; main unchanged. CI not dispatched.

## 0.90.1 candidate: scientific architecture consistency audit

Static inventory confirms 47 operation/example/credit keys aligned across 13 declared modules. Corrects catalogue smoke-check report identity validation; eight isolated tests passed, including three new regressions. See SCIENCE_ARCHITECTURE_AUDIT.md for scope and pending release gates. Full catalogue execution and CI not run; main and native package unchanged.

## 0.90.2 candidate: numerical quadrature convergence guard

Corrects a false-convergence case in adaptive_integral: polynomial 65*x^4 - 16*x^6 on [0,1] gives identical 2- and 4-panel Simpson estimates, yet the 4-panel result has absolute error approximately 0.00595238. The bounded polynomial antiderivative is now independently evaluated using exact Fraction arithmetic on the validated binary64 coefficients and endpoints. Convergence requires BOTH the Simpson estimate and exact rational error of the computed float to satisfy the requested tolerance. Adds reference_abs_error (rounded float for reporting); integral, panel budget, existing reason labels and operation signature unchanged. The reference is exact for the represented inputs, not arbitrary original decimal precision. Still not a general-purpose integrator for arbitrary functions. No new external dependency.

Local tests: 10/10 passed (0.024 s), including 2 new tests, one false-convergence regression and 60 seeded rational-reference comparisons. At tolerance 1e-8 with maximum 1024 panels the example converges at 128 panels, reference absolute error 7.448849410301201e-9. Source/test Git blob hashes checked against locally executed files. Full catalogue, application integration and CI not run; main and native Cargo package unchanged. This increment addresses one NEWTON numerical issue, not a full numerical audit of all engines.

## 0.90.3 candidate: native scientific matrix comparison

Expose the existing Rust compact matrix product through optional PyO3 matmul_compact. Default routing unchanged. Standalone omega_native_check.py compares matmul, matmul_lanes and matmul_compact with math.fsum on four fixed scientific fixtures each: cancellation, scalar, rectangular odd inner dimension and 64x64. Checks shape, finite output, input preservation and absolute error <=1e-10. Warm-up then 1–5 measured native Python calls; input copies and reference validation excluded from timing. Reports unavailable separately and exits 2 for missing methods (1 if any available method fails, 0 only when all pass). Does not certify SIMD instructions or a speedup.

Six local Python tests passed in 0.292 s using doubles, including twelve positive fixture checks. The actual diagnostic found all three methods unavailable and exited 2. Cargo/rustc and native extension absent locally; new binding not compiled, Rust/GPU/assembly/CI validation pending. Run python python/omega_native_check.py --repeats 3 after building the optional binding, and cargo test --lib matrix::tests for the core. Tested Python file hashes checked against Git tree. Candidate server version 0.90.3; native package version and main unchanged.

## 0.90.4 candidate: repeated scientific CPU/CUDA verification

Strengthens the existing explicit GPU diagnostic with 1–5 timed calls after a validated warm-up, median end-to-end Python call duration, worst absolute error including warm-up, independent output shape/finite/type validation and backend/dtype metadata checking. No default routing change. Logical tensor payload remains bounded to 98304 bytes; free device memory is a preallocation snapshot, not a guarantee or measured total VRAM. CPU and CUDA checks remain explicit; no silent fallback.

Actual local tests: 10 collected, 9 passed, 1 skipped (CUDA unavailable), 0 failures; 0.036 s. PyTorch 2.10.0+cpu, 64x64, five measured calls: median 2.425844 ms, worst error 2.220446049250313e-15, logical payload 98304 bytes. Actual CUDA diagnostic returned unavailable. This is not GPU validation, a speedup claim, or total memory measurement. Source/test/dependency hashes checked against the Git tree. Run python python/omega_gpu_check.py --backend cuda --size 64 --repeats 5 on a compatible CUDA machine. Full CI, native compilation and device tests pending; main unchanged.

## 0.90.5 candidate: chronological scientific model selection

Adds opt-in split_strategy="forward" to ridge_select. Existing seeded kfold remains default. Forward uses expanding training prefixes, then contiguous disjoint validation blocks, with initial prefix max(2,n//(folds+1)); requires at least one validation row per fold. Pooled RMSE covers only validated rows. Standardization is training-only per fold when enabled. Select alpha, refit on all training rows, then evaluate the externally supplied holdout. At most 31 fits, unchanged credits and operation count. Seed has no effect in forward mode (reported null). Reports training/validation fold sizes and validation_count; chronology_verified is false because input order, label availability, feature provenance, grouping and external holdout independence are the caller's responsibility. No timestamps, temporal gap or purging, no automatic retraining, no generalization guarantee.

Local execution: 23 tests passed (0.022 s), including five new forward tests and 18 existing ridge/selection/standardization tests. Synthetic 14-row training and two-row holdout example, 3 folds, alpha candidates .1 and 1, standardized: selected .1; pooled validation RMSE 4.342483526421095; holdout RMSE 4.683865281335097 and R2 .9194174693344488. Small synthetic example is not evidence of real-world predictive skill. Verified source/test/dependency blobs against local files before branch update. Full catalogue, HTTP, CI and native build not run; main unchanged.

## 0.90.6 candidate: scientific task metadata integrity

Backup verification now checks task operation count (1–16), priority, state/result consistency, error count and the format of report fingerprints. Completed tasks must have zero errors; partial tasks must have 1–operations errors. Queued, failed and cancelled tasks must have no result metadata. No schema migration, no change to task execution or retention, no overwriting of backups. Format verification cannot establish report authenticity or existence after historical report eviction.

Seven isolated tests actually passed locally (0.001 s), including SQLite in-memory roundtrip and corrupted completion metadata. Added an end-to-end backup regression that remains unexecuted, covering rejection of a corrupt finished task and cleanup of a rejected snapshot. Existing full backup suite, historical compatibility, HTTP and CI remain unvalidated. Source and isolated test blob hashes verified before updating branch. Main unchanged. No real user database accessed.

## 0.90.7 candidate: scientific Studio report freshness

Adds an accessible persistent report-status notice distinguishing no report, loaded history, submitted plan text and results from a previously submitted plan after editing. Captures the submitted editor text before the async request; edits during the request remain distinguishable. Exact text comparison is intentionally conservative (even whitespace changes are flagged); this does not attest numerical correctness or independent report authentication. Catalogue replacement and visual-builder writes dispatch the same input event as CSV preparation and manual edits, invalidating stale analysis/resource previews and hiding the outdated visual editor when necessary. Existing server execution, result export and storage unchanged; no new dependencies.

Six Node.js unit tests actually passed on the extracted notice core fixture (Node 22.16.0). Tests cover initial/history states, matching and changed text, reverting edits and invalid states. Browser DOM, asynchronous UI integration and full CI not run. Source/test readback verified, test blob checked against the locally executed test. Main and native package unchanged.

## 0.90.8 candidate: scientific SQLite path portability

Adds a real temporary SQLite file probe using a name containing spaces, accented characters, # and %. Tests write/read roundtrip, percent-encoded file URI mode=ro, rejection of writes by SQLite with SQLITE_READONLY, and unchanged original rows. The existing strict readiness command now requires all three probes (SQLite file, loopback ephemeral port, Unicode read-only URI). No user data accessed, no new external dependency. Existing manual Linux/Windows/macOS release workflow already invokes strict readiness; no workflow dispatch.

Actual local execution: 7/7 unit tests passed (0.018 s); strict readiness returned 3/3 verified on Linux x86_64 Python 3.13.5. Rust executable absent, full application verification false. Android, Windows, macOS, real browser, native compilation and full CI remain unvalidated. This is a targeted portability diagnostic, not a platform certification. Verified source/test blob hashes before branch update. Main unchanged.

## 0.90.9 candidate: scientific regression and release test coverage

Local verified subset of 68 files: 237 Python tests collected, 234 passed, 3 skipped (two CUDA, one native extension), no failures. 34 of 82 test modules run, remaining 48 unexecuted. Manual release workflow adds three Studio JavaScript test files. See SCIENCE_VALIDATION_0909.md for scope and pending gates. No CI dispatch, no complete release certification; main unchanged.

## 0.90.10 candidate: scientific release metadata and distribution preparation

Separate Studio, Rust, native binding and report schema versions; static read-only metadata verification with seven isolated tests passed. Manual release gate and current candidate documentation added. No packaged release or full certification. See SCIENCE_DISTRIBUTION_0910.md.

### 0.90.10 hotfix: strict Rust Clippy gate

GitHub Actions run 48618215253: all 72 Rust tests passed on Linux and all 72 passed on Windows before the strict Clippy gate rejected two constant-size chunks_exact calls at src/lib.rs:124. Replaced them with slice as_chunks::<4>() (Rust 1.88 or newer) and iterated the remainder slices directly. Preserves equal-length validation, ordered four-product staging, compensated accumulation and scalar tail; no lint suppression or CI weakening. No version bump. Existing lane tail/cancellation and error tests retained. Local rustc/cargo unavailable; new commit requires rerunning release workflow. No new CI run dispatched by this change. macOS job was queued at inspection.

### 0.90.10 hotfix: Windows scientific Studio compatibility

Run 48619982236 at fc678b9: Linux release workflow passed (72 Rust tests, 586 Python collected with 9 skipped, native binding built and 11 native tests passed). Windows Rust tests, strict Clippy, release build and preflight passed; Python suite failed two tests, CPU telemetry interval and duplicate port binding. macOS was queued at inspection.

Use perf_counter for elapsed CPU measurement, retain the prior baseline on a repeated clock tick, and use a bounded polling assertion in the HTTP test (no synthetic CPU value). A Windows-only HTTPServer subclass disables reuse and requests SO_EXCLUSIVEADDRUSE before binding; normalize Winsock bind errors 10013 and 10048 as unavailable ports (10013 can also indicate a reserved or denied address). Other errors propagate. POSIX binding unchanged. Existing loopback-only binding and ten-port retry bound preserved. Five isolated tests passed locally on Linux (0.004 s), including real local bind collision, simulated Windows bind options/error codes and repeated clock ticks. New full HTTP regression and real Windows behavior require CI; no claim of completed Windows certification. Local source/test blob hashes checked. No version bump, no new CI dispatched.

### 0.90.10 hotfix: Windows Studio test line endings

Run 48621853127 at d7729b5: Linux and macOS release jobs passed. Windows passed Rust tests, strict Clippy, release build, preflight and all 582 non-skipped Python tests (591 collected, 9 skipped); three JavaScript test files failed before individual assertions because CRLF checkout line endings did not match LF extraction markers. Normalize CRLF to LF in the HTML source read by each test file only. No change to application code, assertions, CI gate, user data or version. Local Node 22.16.0 regression: all 16 assertions passed with LF and all 16 with CRLF (32 successful test executions), using extracted core fixtures checked against the current GitHub HTML by length and FNV-1a fingerprint; not a full-browser test. Published test blob hashes checked against local executed files. Real Windows CI on the new commit still pending; no CI dispatched.

### Scientific hardening: native numerical acceptance gate

Baseline ba101ec: release run 48623418870 succeeded on Linux, Windows and macOS. Each platform: 72 Rust tests, 591 Python collected (582 passed, 9 skipped), 16 JavaScript passed. Linux also built PyO3 and passed 11 native binding tests. Total 2021 successful executions across platforms, 27 skipped; not distinct test count. No hardware SIMD or CUDA certification from this evidence.

Native checker now includes the validated warm-up error in the maximum absolute error while excluding warm-up latency from the median. Added one regression test; all seven checker tests passed locally (0.355 s) with reference doubles. Actual local CLI correctly returned 2 (native module unavailable), not success. Source/test Git blob hashes matched locally executed files. Manual Linux release workflow now requires the actual installed extension to pass all three matrix methods across four numerical fixtures at absolute tolerance 1e-10. Three timed repeats after one validated warm-up; 12 method/fixture comparisons. Workflow change not yet run; no SIMD instructions, GPU or Android verified by this gate. Studio/package versions unchanged. No CI dispatched and main unchanged.

### TITAN: scientific SIMD capability inventory

Adds a dependency-free, read-only Rust example with safe architecture-specific feature detection. x86/x86_64: SSE2, AVX, AVX2, FMA, AVX-512F; AArch64: NEON. Other architectures explicitly unsupported by this inventory. Reports runtime feature availability and build target feature flags separately, with kernel_vectorization_verified=false and instruction_execution_verified=false. These are diagnostic indicators, not instruction traces, benchmarks or evidence that dot_lanes emitted SIMD. Does not change numerical code, use unsafe code, enable native target flags, or force a CPU backend. Run `cargo run --release --example simd_capabilities`. Manual release workflow runs the inventory on Linux, Windows and macOS. Android requires a separate native execution. Local Rust compiler absent; example and workflow reviewed statically, not compiled or executed. Prior successful release applies only to ba101ec; no new CI dispatched. Version and main unchanged.

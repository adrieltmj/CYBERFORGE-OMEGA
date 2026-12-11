# DAEDALUS CREATION ENGINE — C2/C5 first increment

DAEDALUS compiles structured scientific goals into plans using only existing registered operations. It is a deterministic rule-based designer, not an LLM or general-purpose invention system. The six skills are versioned in code; each exposes required/optional parameters and a reproducible example.

| Skill | Method |
|---|---|
| linear_model | Select rational Gaussian elimination for explicit exact square systems; numerical pivoting for square systems; QR for overdetermined systems |
| interpolate | Construct an exact polynomial from distinct rational points |
| signal_lab | Generate a harmonic signal then analyze its actual samples with FFT |
| filter_design | Construct FIR coefficients, zero-pad by convolution with an impulse, then analyze their spectrum |
| thermal_compare | Prepare two independent thermal diffusion experiments with the same initial conditions and distinct ratios |
| sample_study | Descriptive statistics and seeded bootstrap interval |

GET /api/creation/skills exposes the catalogue. POST /api/creation/design accepts exactly {goal,parameters}, rejects unknown or missing parameters, validates supported shapes, constraints and admission credits, and returns a preview with rationale, assumptions, expected checks, dependency analysis and SHA-256 fingerprint. No numerical operation executes or report is saved by design. Expected checks are descriptions, not completed verification. Singular systems and other solver-specific numeric failures remain possible.

The laboratory exposes a goal selector, parameter fields (JSON literals for structured data), design preview, and explicit confirmation before replacing the draft. Execution is separate via the existing sequential or multicore controls. A changed parameter invalidates the preview. Skill versions are fixed in source; no user-authored or automatically learned skill execution is enabled.

Signal and filter chains are capped at 128 samples because of the existing result-transfer budget. The thermal comparison is limited to 512 cells per candidate. Different diffusion ratios need not correspond to equal physical time. The spectrum of the zero-padded filter uses the existing one-sided amplitude normalization, not raw transfer gain. Polynomial interpolation is not physical law discovery. No optimization or general natural-language understanding is claimed.

C2 structured scientific planner and C5 initial skill library have source implementations; C6 assistant, C8 controlled learning, generalized model selection and automated validation are future work. The operation registry remains at 36 operations: skills compose them rather than add new solvers. Tests for preview purity, deterministic design, method selection, linked execution and HTTP persistence are prepared but unexecuted. No compilation or benchmark has been initiated. Final V59 validation remains required.

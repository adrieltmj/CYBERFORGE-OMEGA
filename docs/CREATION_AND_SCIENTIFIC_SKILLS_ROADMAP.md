# OMEGA — Creation and scientific know-how

This workstream supplements the V59 release gate and the existing power roadmap. It defines capabilities to implement, not capabilities already achieved.

| Milestone | Deliverable | Acceptance evidence |
|---|---|---|
| C1 Design Studio | Create signals, mathematical objects, datasets and reusable experiment templates from explicit parameters | Known analytic fixtures and reproducible generated artifacts |
| C2 Scientific planner | Transform a structured goal and constraints into a typed operation graph with a justified method selection | Catalogue-only operations, valid dependencies, resource estimates and review before execution |
| C3 Model construction | Build mathematical models, parameterized physical simulations and trainable local models | Explicit assumptions, test data, residuals and model evaluation |
| C4 Optimization | Compare candidate designs under constraints, select best measured objective, report alternatives | Reproducible bounded searches and independent evaluation |
| C5 Scientific skill library | Versioned procedures for statistics, signals, numerical methods, simulation and ML | Procedure contracts, examples, limitations and regression cases |
| C6 Experiment assistant | Explain why a method applies, identify missing data, propose repairs for failed experiments | Evaluation of grounded explanations and safe refusal when no supported method exists |
| C7 Controlled execution | User-approved execution of validated plans, resource-aware scheduling, cancellation and traceability | No arbitrary code execution or uncontrolled external actions; bounded tests |
| C8 Knowledge and learning | Save validated outcomes and procedure evaluations, improve selection using measured evidence | Versioned changes, held-out evaluation, rollback; no claimed general self-learning |
| C9 Deliverable creation | Export datasets, model reports, charts and reproducibility bundles | Verified manifests, readable reports, recorded provenance |
| C10 Final skill validation | End-to-end goals covering create, analyze, validate, improve and deliver | Explicit expected results, failure tests and reproducible independent checks |

First C1 increment: MIRAGE signal_generate and fir_lowpass create mathematical signals and digital filter coefficients, signal_spectrum and signal_convolve analyze or transform them. A structured create→analyze workflow is covered by a prepared test. There is no general natural-language designer, autonomous invention, LLM, or unrestricted creator yet.

The native FFT command supports power-of-two lengths through 16,384. The Python laboratory spectrum accepts at most 1,024 samples and reports a single-sided amplitude spectrum without windowing or padding. Native results are cross-checked against Python, so acceleration is unmeasured. Convolution is linear and uses zero padding with a 1,024-output bound. FIR filters use odd 3–127 tap Hamming-windowed sinc design with unit DC gain; no guaranteed stopband attenuation is claimed. Synthesis supports up to 16 sinusoidal components and 1,024 samples. Existing inter-operation vector transfer limits (128 values) and report limits remain; larger datasets need a separate bulk route. All new tests remain unexecuted. No compilation is triggered before the final V59 gate.

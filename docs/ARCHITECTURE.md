# OMEGA 0.9 — Rust foundation

The public Rust kernel starts with bounded numerical operations: descriptive statistics, compensated dot products and trapezoidal integration. The CLI exposes statistics as JSON. No external crates or unsafe Rust are used.

## Status
The Python 0.8 archive remains separate for now; the full Python migration, native bindings, GPU computing and GUI are future work. Tests are supplied, with CI intended to verify the Rust toolchain. No performance claim is made before measurement.

## Run
- cargo test --all-targets
- cargo run -- stats 1 2 3 4

The research scope is scientific computing and defensive research using synthetic data. The software does not implement real-world attack execution.

## 0.10 matrix engine
Dense row-major matrices up to 128 by 128. Addition, transpose, identity and compensated multiplication. The CLI and Python adapter allow a combined 256 input scalars per matrix multiplication. No native Python extension yet. The 0.8 archive remains separate. No benchmark speedup is claimed.

## 0.11 scientific acceleration
The native signal module supports forward and inverse radix-2 FFT up to 16,384 complex samples. Linear systems and Cholesky factorization use the existing bounded matrix representation (up to 128 by 128). The solver rejects near-singular pivots based on row scale; Cholesky requires exact symmetry. The benchmark compares FFT with direct DFT and reports numerical error and timings, without asserting a speedup. These new operations are Rust library APIs; Python bindings remain future work.

## 0.12 parallel scientific foundation
Scoped standard-library threads perform ordered batch statistics and matrix row-block multiplication. Requested workers are bounded to eight and clamped to available logical parallelism and job count. Each batch permits 64 datasets, 100,000 samples per set and 400,000 total samples. These are workload limits, not OS CPU/RAM quotas. Parallel matrix results preserve the serial accumulation order. The benchmark verifies equality and reports median timings without a speedup guarantee. The original Python science module is migrated separately with ten focused tests; the remaining historical modules are not yet imported. No new external Rust dependencies.

## 0.13 modular scientific foundation
The root package remains the public numerical library and CLI, and the workspace includes the omega-experiment crate depending on that library. Existing CLI commands remain unchanged. The new experiment API accepts only typed statistics, dot products and trapezoidal integrals, rejects duplicate IDs and oversized plans before running, preserves result order and reports individual calculation errors. Plans are currently sequential and in memory; there is no arbitrary command execution, persistent experiment store or external scheduler. Run cargo test --workspace --all-targets to test both packages.

## 0.14 optional native Python integration
The separately built omega_native PyO3 extension exposes statistics, dot products, trapezoidal integration, dense multiplication, linear solving and real FFT directly to CPython. Input lists are copied into bounded Rust vectors; this is not a zero-copy or GIL-free interface. PyO3 is pinned to 0.23.5, and the extension is outside the default workspace to keep the CLI independent of Python build tools. Ten focused native integration tests require installing the extension first. GitHub Actions remains manual; neither native compilation nor performance improvement has yet been confirmed.

## 0.15 scientific memory
SQLite standard-library cache for five explicitly selected scientific operations. Canonical JSON requests include the engine version and are SHA-256 keyed; stored results are checksummed with the request key. Writes are serialized with BEGIN IMMEDIATE and recheck for concurrent inserts. History supports operation filtering and restore by key. Limits: 256 retained records, 128 KiB per JSON request or result, SQLite max_page_count requested at 16,384 (not a hard OS disk quota). No arbitrary execution or remote synchronization. Checksums are not signatures. The optional native extension stays at 0.14.0. The default Rust kernel remains dependency-free.

## 0.16 NEWTON
Python standard-library Fraction implements exact evaluation, differentiation and antiderivatives of bounded univariate polynomials. Exact evaluation enforces an 8192-bit numerator/denominator budget. The input limit is degree 32; an antiderivative may have degree 33. Numerical bisection and golden-section minimization enforce finite bounded intervals and a maximum 256 iterations, expose convergence and use ordinary floating-point arithmetic. Minimization assumes unimodality; convergence is an interval criterion, not a certified value error. Five operations are added to the SQLite allowlist with engine version 0.16.0. The native module remains 0.14.0. GitHub workflows are manual only.

## 0.17 TITAN optional tensor computing
Python exposes bounded matrix products through an independent standard-library CPU backend and optional PyTorch CPU/CUDA backend. Each result names its actual backend and float64 precision. Automatic selection only falls back when CUDA is unavailable; execution errors remain visible. Input dimensions and scalar magnitudes are bounded. The default Rust workspace and CLI are unchanged apart from version metadata. Native Rust GPU, device benchmarking and larger workloads are deferred. The local test suite passed eight tests, with the CUDA hardware test skipped. No GitHub workflow was dispatched.

## 0.18 PROMETHEUS neural foundation
The Python standard-library binary classifier has one configurable tanh hidden layer and one sigmoid output. It implements stable binary cross-entropy, manual backpropagation and seeded SGD. Input dimensions, data values, sample count, epochs and combined work are bounded. State export returns a copy, and restoration validates schema, shapes and numeric values. A JSON roundtrip test verifies identical predictions. Evaluation is separate from parameter updates, but the demonstration reports training-set metrics only. No generic tensor autodiff, GPU training, model registry or autonomous model updates. Ten local tests passed; published source and test blob hashes matched the tested files. No GitHub Actions run was dispatched.

## 0.19 controlled neural learning
The standard-library trainer copies the classifier and rejects exact overlap of training and validation rows. It reuses SGD, measures validation loss after each epoch and restores the best checkpoint that satisfies minimum improvement. Early stopping is based on patience. This is not a guarantee against overfitting or other forms of dataset leakage. The SQLite model registry supports save, load and same-dataset comparison with immutable-by-API SHA-256 identifiers, bounded to 64 snapshots; restoration permits manual rollback by selecting a previous ID. No automatic promotion, generic autodiff, Adam or GPU training yet. All 21 neural tests passed locally, and source and test hashes matched published blobs. CI remains manual.

## 0.20 differentiation and optimization
PROMETHEUS Math adds a bounded reverse-mode scalar graph with local derivatives, gradient accumulation for shared nodes, Adam with bias correction and transactional step validation, and binary classification metrics. No extra dependencies. Limits: 4096 graph nodes, 2048 optimizer parameters, 10000 metric samples. The 13 focused local tests passed; source and test blobs match the tested files. The optimizer is not yet wired into the existing classifier, and there is no multidimensional autodiff, GPU training, or drift monitoring. GitHub Actions remains manual.

## 0.21 mini-batch Adam training
The classifier now has an optional Adam training path using analytic backpropagation, deterministic shuffling, mini-batch gradient averaging, L2 regularization on weights (not biases) and a validated copied model. The earlier SGD and validation-driven trainer remain unchanged. Feature standardization is separate and must be fitted only on training inputs. Standardized mean-shift flags are descriptive and do not detect all distribution changes. Ten local tests passed in 0.034 seconds, including gradient finite differences, deterministic training, input validation and limits. Published source and test blob hashes match the local tested files. No optimizer checkpoint persistence or multidimensional tensor autodiff yet. CI remains manual.

## 0.22 differentiable tensor foundation
TensorTape is a bounded, CPU-only reverse-mode graph implemented in standard Python. Immutable tensor values use flat row-major storage, rank 1–4 and checked shapes. Same-shape elementwise add/multiply, reshape, sum, tanh, ReLU and rank-two matmul are differentiated; shared nodes accumulate gradients and disconnected nodes return zeros. The scalar-output gradient pass rejects nonfinite or out-of-budget values. Graph limits are 256 nodes and 65536 stored elements, with 4096 per tensor and 64 per dimension. Twelve focused tests passed locally; both published Git blob hashes match tested files. Broadcasting, general tensor contractions, GPU acceleration, optimizer checkpoints and integration with existing neural training remain future work. GitHub Actions remains manual.

## 0.23 stacked multiclass neural network
DenseNetwork uses the existing TensorTape for dense matrix operations, tanh hidden layers and stable one-hot categorical cross entropy. The tape computes the gradient of the cross entropy with respect to logits and target values. Predictions use shifted softmax. Adam averages per-sample gradients over seeded mini-batches; the original model is not modified. Architecture limits: 1–4 trainable layers, widths 1–16 (output 2–16), up to 1088 parameters. Training limits: 128 samples, 300 epochs, 2,000,000 parameter-sample-epochs. Twenty local tests passed, including eight new tests and twelve tensor regressions. Git hashes of the changed sources and test match the local files. CPU only; no attention, optimizer persistence or independent generalization assessment. GitHub Actions remains manual.

## 0.24 Transformer inference foundation
A CPU-only reference implementation of scaled dot-product attention, causal masking, sinusoidal position encoding, multi-head attention with seeded Q/K/V/O projections, residual connections, non-affine layer normalization and a width-doubling GELU feed-forward layer. Bounds: 64 sequence positions, model width 32, head count dividing width; input and intermediate attention values must respect numeric bounds. The maximum block uses 8192 initialized matrix weights. No gradients, learned embeddings, language model head, tokenizer, checkpoint persistence or GPU support. Eleven new local tests passed and published blobs match the locally tested sources. CI remains manual.

## 0.25 language baseline
Immutable character bigram counts trained from bounded text, add-one smoothing, fixed vocabulary, deterministic sampling and validated JSON roundtrip. Evaluation reports negative log-likelihood and perplexity against uniform prediction. No Transformer training, subword tokenizer or natural-language understanding. The 10 focused tests passed locally and both published blobs match the tested files. See QUALITY_GATES.md for the 1.0 acceptance criteria. Full CI remains manual and pending.

## 0.26 contextual language baseline
ContextModel is a CPU-only position-specific linear softmax classifier of next characters. The fixed context is 1–4 characters, vocabulary 2–16, with at most 1040 weights and biases. It implements stable log-softmax, seeded SGD on a model copy, explicit work limits, validated JSON model state and seeded sampling. The 10 new focused tests passed locally and source/test Git blob hashes match. A synthetic periodic pattern test compares the same eight prediction targets with smoothed bigram counts; no general language capability is claimed. Transformer training, embeddings and optimizer checkpoint persistence remain pending. No GitHub Actions run was dispatched.

## 0.27 tokenizer and embeddings
A bounded UTF-8 byte-pair tokenizer learns deterministic adjacent-pair merges with stable tie breaking. It starts with all 256 byte symbols and allows 64 additional merges; state restoration validates ordered references and token byte sizes. Strict UTF-8 decoding rejects invalid byte sequences. The separate embedding table implements lookup and explicit sparse SGD updates, accumulating gradients for repeated IDs, validating all updates before committing them and exporting JSON-compatible state. Bounds: 320 tokens, 32 embedding dimensions, 256 IDs per lookup/update, 8192 UTF-8 bytes per text. Twelve focused tests passed locally, and published source and test blob hashes match. No integrated Transformer training, optimizer persistence or production tokenizer benchmark yet. GitHub Actions remains manual.

## 0.28 differentiable attention
AttentionTape extends the existing CPU tensor graph with transposition and stable row softmax, including causal masking and their vector-Jacobian products. Ordinary operations reuse the base tape's derivatives through local graphs. AttentionLayer uses trainable single-head Q/K/V projections, mean squared error and Adam. Bounds: width 8, 16 positions, 192 parameters, 200 epochs and a combined work limit. Eight new tests and twenty regression tests passed locally, including finite differences and causal prefix invariance. Source and test blob hashes match the tested files. Multi-head training, full Transformer integration, GPU performance, optimizer checkpoints and independent corpus evaluation remain pending. CI remains manual.

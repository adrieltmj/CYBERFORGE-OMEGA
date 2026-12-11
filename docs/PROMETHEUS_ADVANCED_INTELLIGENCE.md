# PROMETHEUS ADVANCED INTELLIGENCE

Adds dense_model_search, increasing the scientific registry to 37 operations, and classifier_design, increasing DAEDALUS to seven structured skills.

The new operation trains one to four dense classifier configurations on CPU, with explicit architecture, learning rate, seed, batch size and epoch budget. Each architecture has one to three hidden layers, widths up to 16 and at most 864 trainable parameters (existing DenseNetwork bounds). The operation requires independent user-supplied training, validation and test sets of 1–64 rows each and rejects identical feature rows across splits. This is a narrow leakage check, not a guarantee against correlated or temporal leakage. The training split must cover every output class.

Adam moments persist throughout each candidate's training. Validation cross-entropy is evaluated before and after each epoch; the best checkpoint is restored and patience-based early stopping is supported. At most 100 epochs per candidate; a combined conservative work budget of 300000 units applies. Candidate selection minimizes validation loss, with smaller parameter count and input index as tie breakers. Only the selected model is evaluated on the test split. Training and test metrics, confusion matrix, multiclass Brier score, candidate histories, seed and split fingerprints are returned. Test data must not be reused to tune later experiments if independent evaluation is desired.

The selected model is exported using the existing hashed model schema, compatible with ATHENA registry and inference. Candidate validation histories are selectable in Results Studio; candidate summaries are displayed in the neural viewer. The structured DAEDALUS skill validates the request without training and produces a reviewable plan.

No LLM, GPU training, online autonomous learning, large-model training or demonstrated generalization is claimed. There is no automatic replacement of registered models; pinning remains explicit. All tests are prepared, not executed. No compilation, training job or benchmark has been launched during development. Final validation remains deferred to V59.

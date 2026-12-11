# PROMETHEUS 0.94.3 — controlled deep learning

Base: 4ff70c550b810141b0ff7a8c7789c508fad844eb.

Adds dense_train_controlled, a bounded numeric tanh/softmax classifier
using the existing TensorTape, Adam and dense model state format.
Separate train, validation and test splits (1–64 rows each), with exact
cross-split feature overlap rejected and all output classes represented
in training. Architecture 3–5 widths, each <=16; 100 epochs maximum;
150000 parameter-row work units (policy, not measured FLOPs).
Mean batch gradients include L2 weight regularization excluding biases,
then global L2-norm clipping. Validation cross-entropy selects the best
observed epoch including zero, with patience based on min_delta;
test metrics are computed only after restoration. Records validation
history, gradients/clipping counts, split hashes and model state.
The existing dense registry can consume the same state format.
No automatic training, new activation, GPU implementation, guaranteed
generalization or statistical independence. Five tests authored; no
runtime execution or compilation in this increment. 62 operations
overall, 11 PROMETHEUS. 24 admission credits. Studio candidate 0.94.3;
other component versions unchanged. Next: attention and transformers.

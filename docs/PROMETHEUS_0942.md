# PROMETHEUS 0.94.2 — bounded supervised machine learning

Base: 2ba7a76d09f3b9a6baef9b9e5b30e743f0352bff.

Adds two explicit operations, tree_classify and forest_classify, using numeric
CART Gini splits and a seeded bootstrap ensemble with per-node random feature
sampling. Limits: 64 rows per split, 16 numeric features, 16 class IDs,
depth 1–5, minimum leaf 1–8, forest 1–16 trees. Fixed tie-breaking by
feature, threshold and class ID. Reject exact cross-split feature overlap,
unseen test labels and single-class training. Results include predictions,
vote fractions, confusion matrix, training/test accuracy, majority baseline,
split counts and split fingerprints. Vote fractions are not calibrated
probabilities; feature split counts are not causal importance. No guarantee
of generalization or independent data. Tree structure is returned for the
single tree; forest is an evaluation operation, not a persistent model.
Existing dense registry format is unchanged. No hyperparameter search
or automatic training added; existing ridge cross-validation remains.
Two registered operations, 61 overall and 10 PROMETHEUS; credits 8 and 24.
Six tests authored, execution and compilation deferred. Studio candidate
0.94.2; no dependency, Rust/native/report schema changes.

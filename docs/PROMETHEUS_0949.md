# PROMETHEUS 0.94.9 — evaluation and explainability

Base: 5cd167a343b00f2753a0af4fa9d16ae0b264ed57.

Adds classification_report for 1–64 labelled observations and 2–16 classes.
Validates normalized finite probabilities, returns confusion, per-class
precision/recall/F1, macro-F1, balanced accuracy, clipped log loss,
multiclass Brier, equal-width top-label ECE, entropy, error indices and
confidence-threshold coverage/selected accuracy. Undefined ratios are null.
This diagnoses calibration but does not fit a calibrator, establish
independence or estimate epistemic uncertainty.

Adds dense_explain for verified Float64 or reconstructed INT8 dense states.
Exact Shapley contributions to one fixed class probability under a specified
baseline-replacement game; at most 8 features and 256 coalitions, with
150000 parameter-coalition policy limit. Uses prepared CPU inference,
checks additivity, returns ranked absolute contributions. Not conditional
or causal SHAP, population importance or proof of model reliability.
No training, database mutation, new dependency or automatic promotion.
Six tests authored, no execution, CI dispatch or compilation.
70 operations overall, 19 PROMETHEUS, 4 and 24 admission credits.
Studio candidate 0.94.9; other component versions unchanged.
Next: PROMETHEUS acceptance preparation.

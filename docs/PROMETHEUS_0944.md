# PROMETHEUS 0.94.4 — numeric attention and transformer stacks

Base: cb35463c39badfcd31eb872252740eea46350262.

Adds multihead_attention for explicitly supplied projected Q/K/V matrices,
with per-head scaled dot-product weights, stable softmax, causal and explicit
boolean masks, exact zeros for excluded pairs and all-masked-row rejection.
Up to 16 queries and keys, width 16, four heads, equal Q/K/V widths.
No learned projections in this diagnostic operation.

Adds transformer_sequence: 1–4 independently seeded existing post-norm
TransformerBlock instances, width <=16, up to 32 numeric tokens, four heads,
input magnitude <=10. Existing blocks supply learned-style but random
Q/K/V/O projections, GELU feed-forward, residuals and layer normalization;
optional sinusoidal positions applied once. No training or text tokenization.
Maximum 8192 random weight coefficients (no biases in existing blocks).
Not a language model, pretrained model or GPU implementation.
Both operations are fixed built-ins, with 8 and 16 admission credits.
64 overall operations, 13 PROMETHEUS. Six tests authored; no runtime
execution, CI dispatch or compilation. Existing APIs and model state
unchanged. Studio candidate 0.94.4; other component versions unchanged.
Next: explicit CPU/GPU training.

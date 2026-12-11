# PROMETHEUS 0.94.5 — explicit training backends

Base: 9fd781c962cb282e93424faff897e32638713ebc.

Adds dense_train_backend with explicit python_cpu (default), optional torch-cpu
and cuda. The Python route delegates to controlled training. PyTorch uses
Float64 tanh dense layers, Adam, regularization of weights, gradient clipping,
seeded host batch order, validation selection and restoration. Outputs use the
existing dense model format and final metrics are computed on Python CPU.
No silent fallback. Before optional import: shape/class/split validation,
150000 parameter-row admission budget and estimated payload policy (<=1 MiB).
CUDA checks device availability and free-memory snapshot; this is not a
peak memory cap, allocator guarantee or hardware reservation.
No cross-device bitwise reproducibility guarantee or performance claim.
No mandatory dependency, automatic training, external GPU allocation or
Transformer training. Six tests authored, optional CPU/CUDA tests skip on
unavailable devices. Catalogue smoke example uses Python only.
65 operations total, 14 PROMETHEUS, 32 fixed admission credits.
No execution or compilation performed. Studio candidate 0.94.5.
Next: controlled continual learning.

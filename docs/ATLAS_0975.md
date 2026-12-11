# ATLAS 0.97.5 — scientific dependency graph compiler

Base: 7f5634d906847d51a815af2b7e391c22300691c9.

Adds atlas_dag_plan: 1–16 unordered built-in scientific stages, 16 KiB
input, existing 128-credit admission and report reservation. Dependencies
are explicit top-level numeric references using the existing exchange
contract. Stable Kahn topological sort, unknown reference and cycle
rejection, independent waves, roots/leaves and predecessor/successor
inventory. Longest weighted path, earliest/latest credit positions,
slack and critical nodes, deterministic tie-breaking. Weights are
admission credits, not elapsed time. Returns a canonical ordered plan
that the existing local workbench can accept, manifest and graph
SHA-256. No automatic execution, distributed transfers, actual parallel
scheduling or numeric validation of future results. Seven tests authored,
not executed; includes local execution of a compiled fixture. 102
registered operations, 4 ATLAS, 16 admission credits. Studio candidate
0.97.5. Compilation deferred. Next: fault tolerance and recovery.

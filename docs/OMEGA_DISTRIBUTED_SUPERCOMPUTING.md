# OMEGA DISTRIBUTED SUPERCOMPUTING — first increment

A transport-neutral scatter/gather coordinator and worker CLI enables independent scientific blocks to run on separate explicitly authorized machines. It is a file-based protocol, not a live network cluster. It introduces no remote shell, public listener, arbitrary code execution, host discovery, remote installation or automatic transfer.

## Workflow

On the coordinator, with the same OMEGA source revision installed on all participating machines:

```sh
python python/omega_distributed_cli.py keygen run.key
python python/omega_distributed_cli.py split plan.json jobs --key run.key --workers 2
```

Keep manifest.json on the coordinator. Transfer each task-N.json to its designated trusted worker using a separately secured channel. Provision the shared 32-byte key through a separate confidential channel. Do not put the key in Git, the task bundle or public storage. Use a fresh key for each experiment where possible, restrict file permissions (Windows ACLs require operator configuration), and delete key copies when no longer needed. Only send data you have permission to share.

On each designated machine, independently:

```sh
python python/omega_distributed_cli.py worker task-0.json result-0.json --key run.key
```

Return the result files to the coordinator and assemble:

```sh
python python/omega_distributed_cli.py merge jobs/manifest.json merged.json result-0.json result-1.json --key run.key
```

The actual number of nonempty shards is reported by split. The merged file contains the original OMEGA report envelope under report and a separate distribution record. No automatic SQLite import. Files are created exclusively; existing outputs are never overwritten.

## Scope and admission

Up to eight workers, 16 independent operations, 128 total credits, 32 credits per shard, and 64 KiB per canonical object/file. Greedy largest-credit-first balancing is a heuristic, not a measured time estimate. Seven allowlisted operations: describe, dot, polynomial, linear_system, rational_linear_system, rational_interpolate and signal_convolve. The first implementation rejects dependencies, GPU, training and arbitrary plugins.

HMAC-SHA256 authenticates each manifest, task and response with a shared secret. A random run ID and task digest bind results to the original plan. Missing, extra, duplicate, cross-run or altered shards are rejected. Workers sharing a key can forge each other's messages; this protocol is not suitable for mutually untrusted nodes. It provides no encryption and no persistent replay prevention at the worker. Use a trusted confidential transfer mechanism and execute tasks only once when practical.

The coordinator uses ORACLE to recompute supported mathematical checks for each result; every shard must pass before assembly. This checks selected numerical claims, not arbitrary result metadata, provenance or scientific validity. No partial success is accepted. The coordinator restores original plan order and report checksum. Verification may offset computation speed gains.

## Validation

Prepared tests cover deterministic serial equivalence, missing/duplicate/cross-run results, authentication, maliciously altered numeric results with a valid MAC, operation restrictions and CLI file exchange. No tests, builds, benchmarks or actual cross-machine runs have been executed. Live authenticated transport, node-specific keys, dependent stages, scheduling retries, job timeouts, multi-GPU distribution, and automatic result import remain future work. The 40 scientific operations and nine creation skills are unchanged. V59 remains the final compilation gate.

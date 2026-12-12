# TITAN INFINITY — durable distributed computing (increment 35)

This extends the existing offline coordinator with persistent SQLite receipt of individually authenticated results. Each shard gets an HMAC-SHA256 key derived from a coordinator-only 32-byte master, a random run identity and the shard index. A worker receiving its key cannot authenticate another shard or reconstruct the master under the HMAC assumption. The coordinator authenticates each response, independently audits supported mathematical claims, and atomically stores accepted results. Duplicate identical results are idempotent; conflicting, foreign, altered or numerically invalid results are rejected. A restarted coordinator can resume receipt, inspect missing shards and assemble only after all results pass. The master is not stored in SQLite.

## Operator workflow

All participating machines need the same OMEGA source revision. Generate a new coordinator key using the existing keygen; keep it secret and never distribute it or commit it to Git.

    python python/omega_distributed_cli.py keygen master.key
    python python/omega_titan_cluster_cli.py create cluster.db plan.json --workers 2 --master master.key --confirm
    python python/omega_titan_cluster_cli.py export cluster.db 0 task-0.json node-0.key --master master.key --confirm

Transfer only the assigned task and node key via separately secured channels to an authorized worker. Do not send the master key. On the worker:

    python python/omega_titan_cluster_cli.py worker task-0.json result-0.json --node-key node-0.key --confirm

Return the result to the coordinator and repeat for all shards.

    python python/omega_titan_cluster_cli.py accept cluster.db result-0.json --master master.key --confirm
    python python/omega_titan_cluster_cli.py status cluster.db --master master.key
    python python/omega_titan_cluster_cli.py finalize cluster.db merged.json --master master.key --confirm

Files are created without overwriting existing files. Protect coordinator database and key files; POSIX file permissions are best effort on Windows. Keep the master available for resume. No encryption or transport is provided by this protocol; key possession is not a physical identity attestation. Worker-side replay is not prevented; repeated execution is explicit. The coordinator re-audits accepted results, which costs CPU time. Limits remain eight shards, 16 independent operations, 128 total and 32 per-shard credits, seven CPU kernels and 64 KiB per canonical object. Resource admission checked before, between and after worker operations; no in-kernel interrupt. No live cluster network, remote installation, GPU distribution, automatic retries or benchmark on separate physical hosts. CLI only; coordinator database is separate from the STUDIO report database. No automatic background execution. Next: high-capacity memory engine.

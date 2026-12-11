# ATLAS 0.97.6 — local scientific recovery

Base: 4afe66a474e0daa6076fd2fd2dc784893d3996c8.

Adds a separate bounded SQLite recovery registry for up to eight
admitted scientific plans. Each explicit advance executes one local
stage through the existing workbench, resolves verified earlier numeric
results and commits a checkpoint transactionally. Completed prefix is
preserved across restarts. The final complete report is saved atomically
with the terminal checkpoint. Manifest deduplication within retained
records, revision digest compare-and-swap, explicit discard confirmation,
64 KiB checkpoint budget with result headroom. Three recorded attempts
maximum per stage; recoverable numerical/parameter rejection terminal,
local RuntimeError/OSError attempts retryable until exhausted. A process
crash or interruption rolls back the in-flight transaction: uncommitted
computation may repeat, and interrupted attempts are not counted. Not
exactly-once execution; no remote agents, automatic retries, restart
daemon or authenticated provenance. Existing persistent queue unchanged.
Five local HTTP services and backup/audit integration. Seven tests
authored, not executed. 102 registered scientific operations, 4 ATLAS.
Studio candidate 0.97.6; compilation deferred.
Next: authenticated scientific exchange contracts.

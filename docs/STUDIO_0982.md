# OMEGA 0.98.2 — project and experiment management

Base: 35b75a83a3e1dcbcb672bab74238e87c78978213.

Local /projects page linked from /studio. Explicit save, list, history
and revision load; scientific plans admitted by ATLAS manifest without
execution. Projects are named groups of experiments, not independent
empty project records. Up to 8 projects, 16 experiments, 8 revisions
per experiment, 64 revisions globally. Slugs and titles validated,
immutable plan snapshots, manifest and predecessor SHA-256,
transactional compare-and-swap expected head. Old revision consultation
does not overwrite history; saving adds a new revision after known head.
No deletion, collaboration, remote synchronization, authenticated
provenance or automatic execution. Read-only dashboard remains separate.
Backup and audit include counts. Existing databases without the table
are accepted. Five loopback tests authored, not executed. 104 registered
operations unchanged; version candidate 0.98.2. Compilation deferred.
Next: scientific editor.

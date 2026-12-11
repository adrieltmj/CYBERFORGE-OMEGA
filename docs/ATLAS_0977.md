# ATLAS 0.97.7 — offline authenticated scientific receipts

Base: 7dcd042eb2bec75910e380f0c790118283fea776.

Trusted local Python library: sign_receipt / ReceiptVerifier.accept.
Only manifest and result digest receipts are accepted, never plans,
commands, URLs or executable content. Versioned canonical JSON, explicit
sender/recipient, sequence, timestamp, SHA-256 content fingerprint and
domain-separated HMAC-SHA-256; constant-time tag comparison. Externally
provision unique 32-byte random shared secrets for each directional
peer relationship. No keys stored, logged, accepted via HTTP or
committed. Up to 8 configured peers, 32 persisted receipt channels.
Timestamp tolerance 60 seconds in either direction; strictly increasing
sequences, gaps allowed, persistent transactional high-water marks.
Replay prevention holds within the current database history; restoring
an older snapshot, deleting the ledger, compromised keys or a privileged
database writer can defeat it. No automatic key rotation, confidentiality,
TLS transport, remote identity proof beyond possession of the shared
key, content verification, or network dispatch. Use a trusted local
operator and do not reuse a channel's key for other purposes. Preserve
sequence state across key changes and restarts. Verification is receipt
authentication, not scientific correctness. Audit and backup validate
ledger structure and checksums without storing secrets. Six tests
authored, not executed. No HTTP services or new pure operations.
102 registered operations, 4 ATLAS. Studio candidate 0.97.7.
Compilation deferred. Next: resource planning.

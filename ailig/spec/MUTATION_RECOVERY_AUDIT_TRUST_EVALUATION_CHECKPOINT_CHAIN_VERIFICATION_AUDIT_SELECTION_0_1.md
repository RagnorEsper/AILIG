# Exact verification audit selection 0.1

`ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-selection/0.1`
selects one audit pair only by exact `request_sha256`.

Both request and result journals are fully recovered through the canonical inventory
before lookup. A match preserves its `pending|complete` state and exact request/result.
Absence is `found=false, entry=null`. There is no fallback by status, insertion order,
count, verification, chain, receipt, or recency. The selection is read-only and its
unsigned representation is bound by `selection_sha256`.

# Exact checkpoint-chain verification selection 0.1

`ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-selection/0.1`
selects one persisted compact verification only by its exact `verification_sha256`.

The complete verification journal is recovered and validated before lookup. A match is
represented by `found=true` and the exact verification. Absence is represented by
`found=false` and `verification=null`. There is no fallback based on chain, receipt,
count, ordering, recency, or any inferred active state. The artifact is read-only and
its complete unsigned representation is bound by `selection_sha256`.

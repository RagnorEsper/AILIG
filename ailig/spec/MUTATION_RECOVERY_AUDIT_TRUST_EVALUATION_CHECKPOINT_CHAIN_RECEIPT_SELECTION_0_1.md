# Explicit compact checkpoint chain receipt selection 0.1

`ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-selection/0.1`
queries the fully validated receipt journal by one exact `receipt_sha256`. A match yields
`found=true` and that receipt; absence yields `found=false` and `receipt=null`.

Implementations validate the entire journal before the exact lookup. There is no
fallback by genesis, target, path, length, filename proximity, or insertion order.
`selection_sha256` binds the request and result.

Selection identifies evidence only. It does not verify the omitted chain, activate the
receipt, choose a preferred head, grant trust, or authorize `apply`.

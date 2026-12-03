# Selected receipt to supplied chain verification 0.1

`ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification/0.1`
is built from a found exact selection and a full chain supplied by the caller. The
builder validates the chain, rebuilds its compact receipt, and requires exact equality
with the selected receipt.

The output embeds the selection and only `supplied_chain_sha256`, not the full chain.
This keeps the proof compact and avoids recursively duplicating already deep evidence.
`verification_sha256` binds the selection, supplied chain identity, and verification
flags. An absent selection or a different supplied chain fails closed.

Verification does not discover, select, activate, trust, or authorize the chain and
grants no `apply` capability.

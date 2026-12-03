# Checkpoint-chain verification audit result 0.1

`ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result/0.1`
records `confirmed` only after the complete immutable audit request validates.

The result binds both `request_sha256` and the exactly selected
`verification_sha256`. Structurally invalid or tampered requests fail before a result is
created; they are never normalized into a misleading success or fallback artifact.
`authorize=false`, `apply=false`, and `read_only=true` remain mandatory, and
`result_sha256` binds the complete result.

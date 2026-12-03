# Checkpoint-chain verification audit request 0.1

`ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request/0.1`
binds an exact, found verification selection to the sole purpose `integrity-review`.

The request is immutable and canonical. `authorize=false`, `apply=false`, and
`read_only=true` are mandatory: the artifact is evidence of intent to inspect, never an
authorization ticket, active-chain pointer, mutation plan, or effect request. An absent
selection is rejected. `request_sha256` binds the complete unsigned request.

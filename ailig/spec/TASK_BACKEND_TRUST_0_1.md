# Backend trust policy and evaluation 0.1

`ailig.task-backend-trust-policy/0.1` names one executor and a nonempty, unique,
canonically sorted set of accepted Ed25519 public keys.

`ailig.task-backend-trust-evaluation/0.1` evaluates a cryptographically valid start
attestation against that exact policy. The result is `trusted/trusted-key` or explicitly
`untrusted` due to `untrusted-key` or `executor-mismatch`.

Both artifacts are immutable and read-only. Signature validity alone never implies
trust, and policy trust does not grant process authority.

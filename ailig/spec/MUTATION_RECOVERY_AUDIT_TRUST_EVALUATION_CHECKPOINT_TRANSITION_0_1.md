# Audit trust evaluation checkpoint transition 0.1

`ailig.mutation-recovery-audit-trust-evaluation-checkpoint-transition/0.1` links two
complete checkpoints explicitly. The current checkpoint must contain a strict superset
of the previous checkpoint's `binding_sha256` identities. Equality, removal, replacement,
or an unrelated set fails closed.

`added_binding_sha256` is the exact sorted set difference. Both checkpoints, the
addition proof, and the `append_only`, `changed`, and `read_only` guarantees are bound by
`transition_sha256`. No filesystem ordering or timestamp is used to infer causality.

The transition proves set growth only. It does not approve the evaluated attestations,
grant trust, issue tickets, or authorize mutation or `apply`.

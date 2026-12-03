# Session-bound recovery audit trust evaluation 0.1

`ailig.mutation-recovery-audit-trust-session-evaluation/0.1` proves which immutable
trust-policy session produced an audit trust evaluation. It embeds the canonical
session-opening receipt and the complete trust evaluation, and requires their
`policy_sha256` values to be identical.

The artifact is canonical and hash-bound by `binding_sha256`. Validators must first
validate both embedded artifacts, then enforce the policy binding, then verify the
binding hash. `read_only` is always `true`; the artifact contains no principal,
authorization ticket, mutation intent, `apply`, or delegated authority.

Python and Rust builders load the policy once through the bounded, non-symlink,
hash-pinned session. Consequently, later replacement of the policy file cannot alter
the embedded evaluation or opening receipt.

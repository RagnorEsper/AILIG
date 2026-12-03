# Session-bound recovery audit trust evaluation inventory 0.1

`ailig.mutation-recovery-audit-trust-evaluation-inventory/0.1` is a canonical,
read-only view of the complete evaluation journal. Optional `policy_sha256` and
`status` (`trusted` or `untrusted`) filters may be combined; `null` means all values.

Implementations must recover and validate the entire journal before filtering. Every
entry remains the complete session-bound evaluation, entries are unique and sorted by
`binding_sha256`, `count` is exact, and `inventory_sha256` binds the filters and result.
An invalid entry that would not match the requested filters still fails the query.

The inventory makes no temporal or frequency inference and grants no authorization,
mutation intent, or `apply` capability.

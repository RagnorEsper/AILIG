# Verification audit inventory 0.1

`ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-inventory/0.1`
classifies every durable request as `pending` or `complete` after fully recovering both
append-only journals.

A pending entry has `result=null`; a complete entry contains the uniquely bound result.
Entries are unique and sorted by `request_sha256`. Orphaned, conflicting, malformed, or
misbound results fail closed before classification. Counts and all entries are bound by
`inventory_sha256`; the inventory is read-only and grants no authority.

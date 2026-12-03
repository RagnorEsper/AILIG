# Compact checkpoint chain receipt inventory 0.1

`ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-inventory/0.1`
is a canonical read-only view of the compact receipt journal. Optional genesis and
target checkpoint filters may be supplied independently or together; `null` means all.

Implementations recover and validate the entire journal before filtering. Entries are
unique and sorted by `receipt_sha256`, `count` is exact, and `inventory_sha256` binds
the filters and result. Corruption outside the requested result still fails the query.

The inventory reports matching evidence only. It does not select, activate, rank, or
authorize any chain and carries no `apply` capability.

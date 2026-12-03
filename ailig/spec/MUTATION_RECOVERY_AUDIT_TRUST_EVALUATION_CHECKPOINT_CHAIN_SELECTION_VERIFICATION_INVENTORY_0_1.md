# Selected-chain verification inventory 0.1

`ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-inventory/0.1`
is a canonical view of the compact verification journal. Optional filters select an
exact `supplied_chain_sha256`, an exact requested receipt identity, or both.

The entire journal is recovered and validated before filtering. Entries are unique and
sorted by `verification_sha256`; count and filters are bound by `inventory_sha256`.
Corruption outside the requested result still fails closed.

The inventory reports verification evidence only. Counts or repeated evidence do not
create preference, trust, activation, chronology, or `apply` authority.

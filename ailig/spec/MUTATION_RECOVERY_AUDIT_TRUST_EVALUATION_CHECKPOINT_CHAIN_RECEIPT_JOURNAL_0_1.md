# Compact checkpoint chain receipt journal 0.1

The journal stores each validated compact chain receipt under `receipt_sha256` using a
synchronized temporary file and exclusive same-filesystem hard link. Identical replay
is idempotent; conflicting, partial, renamed, or invalid content fails closed.

Recovery validates every compact receipt and filename before returning identity-sorted
entries. Receipts for different explicit chains coexist. Presence, filename order, or
repetition is never interpreted as preference, chronology, or head selection.

Persistence records evidence only. It does not verify an omitted full chain by itself,
delegate trust, or grant mutation or `apply` authority.

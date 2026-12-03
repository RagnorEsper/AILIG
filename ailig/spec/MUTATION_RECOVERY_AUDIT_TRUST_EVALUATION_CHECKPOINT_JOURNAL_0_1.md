# Audit trust evaluation checkpoint journal 0.1

The checkpoint journal stores each validated
`ailig.mutation-recovery-audit-trust-evaluation-checkpoint/0.1` under its
`checkpoint_sha256`. Publication uses a synchronized temporary file and exclusive
same-filesystem hard link. Repeating the same checkpoint is idempotent; unreadable or
conflicting final content fails closed.

Recovery validates every checkpoint and embedded full inventory, requires filenames to
match checkpoint identities, and returns entries sorted by identity. Multiple observed
sets coexist, but filename order is not chronology and the journal invents no timestamp,
sequence, or causal relationship.

Historical retention is read-only evidence. It does not grant trust, issue tickets, or
authorize mutation or `apply`.

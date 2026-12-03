# Session-bound recovery audit trust evaluation journal 0.1

The journal persists validated
`ailig.mutation-recovery-audit-trust-session-evaluation/0.1` artifacts under their
`binding_sha256`. Publication writes and synchronizes a same-filesystem temporary file,
then creates the final name with an exclusive hard link. Existing identical content is
an idempotent replay; conflicting or unreadable content fails closed.

Recovery considers only final `.json` entries, sorts them by filename, validates every
embedded receipt, evaluation, policy binding, and canonical identity, and requires the
filename to equal `binding_sha256`. A partial, renamed, or tampered entry blocks the
whole recovery result rather than being skipped.

The journal records evidence only. It does not issue principals or tickets and exposes
no mutation, authorization, or `apply` operation.

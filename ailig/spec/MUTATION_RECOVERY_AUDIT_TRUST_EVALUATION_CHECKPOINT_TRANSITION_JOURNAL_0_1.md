# Audit trust evaluation checkpoint transition journal 0.1

The transition journal stores each validated transition by `transition_sha256` and also
creates an exclusive hard-link claim keyed by the previous checkpoint identity. The
claim makes a second, different successor of the same predecessor a detectable fork,
including concurrent publication attempts.

Recovery validates every transition and claim, requires exact one-to-one agreement,
checks both filename identities, and rejects forks, missing claims, orphan claims,
partial content, and tampering. Identical publication is idempotent. The journal may
contain disconnected chains; it does not invent a genesis or choose a preferred head.

Fork detection is structural evidence only and grants no trust, authorization, or
`apply` capability.

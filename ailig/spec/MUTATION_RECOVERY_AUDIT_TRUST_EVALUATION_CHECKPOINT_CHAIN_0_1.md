# Explicit audit trust evaluation checkpoint chain 0.1

`ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain/0.1` derives a path
only after callers provide both `genesis_checkpoint_sha256` and
`target_checkpoint_sha256`. Implementations validate the complete transition journal,
then follow explicit predecessor claims; they never select a genesis or head implicitly.

Every adjacent transition must match `checkpoint_path`, identities in the path are
unique, `length` is exact, and `chain_sha256` binds endpoints, transitions, path, and
flags. A missing edge, cycle, or unreachable target fails closed. Equal endpoints may
produce the canonical zero-transition path containing that explicit identity only.

`reachable/read_only` proves graph reachability, not policy approval, trust delegation,
authorization, chronology, or `apply` capability.

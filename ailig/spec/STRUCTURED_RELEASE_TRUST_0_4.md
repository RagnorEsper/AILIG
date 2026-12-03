# Structured package release trust 0.4

Package identity hashes prove integrity but not publisher authority. Distribution
therefore uses threshold Ed25519 attestations over the canonical bytes of the complete
`ailig.structured-package-release/0.4` document.

A trust policy contains a sorted set of 32-byte public keys and a threshold. An
attestation contains unique signatures sorted by public key. Evaluation counts only
cryptographically valid signatures whose keys occur in the policy. Unknown, malformed,
duplicate, or invalid signatures never contribute to the threshold.

The trusted registry operation is fail-closed: every supplied attestation must satisfy
the policy before any release is exposed to dependency resolution. Its content hash
binds the policy, releases, original attestations, and replayable evaluations. The
atomic registry store preserves content-addressed generations, switches `current`
only after a complete verified write, and permits rollback only to a generation that
revalidates under the supplied policy.

Key rotation is an authenticated transition. The next policy retains the same policy
identity, explicitly lists revoked old keys, excludes them from its trust set, and is
accepted only when the canonical transition statement has the previous policy's
signature quorum. The trusted resolved build validates the registry again and binds
both policy and registry identities before dependency solving.

Private-key generation,
storage, and signing deliberately remain outside the bootstrap validator; production
publishers must use a hardened signing provider.

Python uses the verification-only bootstrap implementation and Rust uses
`ed25519-dalek`; differential tests require identical policy, evaluation, and registry
artifacts.

# Selected-chain verification journal 0.1

The journal stores each compact selected-chain verification under
`verification_sha256`, using synchronized temporary publication and an exclusive hard
link. Identical replay is idempotent; conflicting, partial, renamed, or invalid content
fails closed.

Recovery validates every embedded exact selection, supplied chain identity, verification
flags, and filename. Verifications for distinct caller-supplied chains coexist without
retaining another copy of those full chains or selecting one as active.

Persistence records that a comparison succeeded. It does not activate the selected
chain, delegate trust, establish chronology, or authorize mutation or `apply`.

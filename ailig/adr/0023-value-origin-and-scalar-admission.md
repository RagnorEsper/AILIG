# ADR 0023 · Preserve distinct value origins in typed bodies

2026-12-15 · Implemented candidate for M4 and later work.

A parameter named `value` and a local operation named `param` both used to
produce the key `param:value`. The second insertion could silently replace
the first. Agreement between the interpreters could therefore reproduce a
translation error.

The bounded and structured 0.3 frontends reserve positional input names
`p00000000`, `p00000001` and so on in precisely the scopes with this collision.
They rewrite the whole ordered parameter list and resolve each source use
through its original binding. This preserves the positional ABI, lexical
ordering, operation IDs, original text and source maps. All unaffected scopes
retain their existing encoding. Profile 0.4 uses the same structured lowering.

Validators reject a second definition of an existing origin before insertion.
This includes direct memory CIR and legacy bodies that require named inputs.
Regenerate affected linked hashes, snapshots and patches from source. An
ambiguous existing artifact has insufficient information to recover the intent.

Memory source requires actual JSON arrays for port lists, including empty
lists. Resource exhaustion is classified by its dedicated exception. Native
scalar emission accepts only the `ailig` ABI with empty effects in every
declared function. Structured memory keeps its separate admission rules.

The [cross-runtime cases](../tests/test_composition_0_4.py) check independent
results, hashes and budget boundaries. The [ELF tests](../../docs/fixtures/test_ailig_m4_scalar.py)
also require object preservation on failure.

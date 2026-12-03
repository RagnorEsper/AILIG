# AILIG Dual Compilation Bundle 0.2

Status: experimental migration contract.

## Purpose

`ailig.dual-compilation-bundle/0.2` is the atomic publication unit while CIR 0.1
and CIR 0.2 coexist. One semantic analysis produces:

- the compatibility `ailig.module/0.1`;
- one `ailig.typed-module-interface/0.2`;
- one `ailig.typed-function-body/0.2`;
- the source map bound to the compatibility module;
- a manifest containing the canonical SHA-256 identity of each artifact.

The bundle identity is the canonical hash of that manifest. Paths, timestamps,
runtime state, and mutable references are forbidden from the identity tree.

## Required bindings

Validation must recompute every child hash and the top-level hash. It must also
prove:

1. the legacy module and typed interface declare the same module identifier;
2. the typed body embeds exactly the supplied typed interface;
3. the source map is structurally valid and bound to the supplied legacy module;
4. every child independently passes its versioned validator;
5. the manifest has exactly the five specified fields;
6. no artifact substitution can be accepted without rebuilding the manifest and
   changing the bundle identity.

The contract proves atomic consistency, not trust or authorship. Signatures,
attestations, authorization, storage policy, and rollback selection remain separate
layers.

## APIs and parity

Python exposes `compile_g_dual_bundle` and
`validate_dual_compilation_bundle`. Rust exposes `compile_g_dual_bundle`,
`validate_dual_compilation_bundle`, and the CLI command `compile-g-dual`.

For identical source and source name, Python and Rust must emit structurally
identical bundles and the same identities. Mutation tests replace each child,
manifest identity, and top-level identity independently and require rejection.

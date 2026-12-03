# ADR 0010 — transparent aliases before recursive type identity

Status: accepted experimental direction, 2026-11-02. No semantic promotion.

Add bounded, module-local transparent aliases to the existing frontends without
changing canonical runtime type identity. This gives reusable names to structural
types and preserves independent Python/Rust lowering and source evidence.

Do not encode recursive declarations by cyclic JSON objects, arbitrary integers,
or silent pointer erasure. Recursive named types require a versioned graph identity
and explicit indirection/ownership contracts coordinated with M2. Indirect dispatch
also requires typed function-value identity and call validation, not string eval.

Keep these obligations open in M1. Cyclic aliases are rejected now; this is not a
claim that recursive systems types are impossible or out of the final language.
SOURCE_ALIAS_0_4.md defines limits, grammar, projection and test requirements.

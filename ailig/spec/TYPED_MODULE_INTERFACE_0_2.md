# AILIG Typed Module Interface 0.2

Status: normative draft implemented independently in Python and Rust.

This contract is the first integration boundary between the AILIG 0.2 type system and
future CIR 0.2 executable modules. It deliberately describes declarations, not
operation bodies. CIR 0.1 execution remains stable while this boundary is proven.

## Canonical shape

An `ailig.typed-module-interface/0.2` contains:

- a module identifier and one language profile;
- a non-empty hash-sorted catalog of complete
  `ailig.language-type-descriptor/0.2` values;
- a non-empty name-sorted function table;
- each function's descriptor identity and export bit;
- a content identity covering the complete interface.

Every descriptor must use the module profile. Every function reference must resolve
to a descriptor whose root constructor is `function`. Every declared function type
must be referenced, and at least one function must be exported. Unknown, duplicate,
unresolved, cross-profile, orphaned, or non-canonical declarations fail closed.

## Why declarations precede bodies

This isolates type identity from operation semantics. The next executable CIR can
bind each port and operation signature to these hashes without retaining free-form
type names. It also gives separate compilation, interface caching, ABI checking, and
AI-generated dependency planning a small deterministic artifact to inspect.

## Next step

`ailig.typed-function-body/0.2` now implements the effect-free SSA core described in
`TYPED_FUNCTION_BODY_0_2.md`. The remaining integration work must:

1. add deterministic execution and receipts for the core;
2. make future operation effects a subset of the containing function type effects;
3. retain lossless source mapping separately from canonical semantics;
4. lower the existing pure AILIG-G subset to this representation.

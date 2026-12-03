# AILIG Pure Freeze Conformance 0.3

Status: normative R1 executable type-freeze gate.

## Purpose

The first pure-profile freeze is a tested compatibility boundary, not a list of
aspirations. A type is executable only when the same normative vector crosses
AILIG-G, CIR, canonical descriptors and bounded execution in both independent
Python and Rust implementations.

## Frozen subset

- primitives: `bool`, `u64`, `i64`;
- bounded constructors: `bytes<N>`, `string<N>`;
- function signatures with empty effects and AILIG ABI.

The machine-readable authority is
`conformance/pure_freeze_0_3.json`. Its coverage must equal the executable
partition of `LANGUAGE_TYPE_REGISTRY_0_3.json`; its exclusions must equal the
`not_frozen` partition. Any drift fails closed.

`unit` and `i32` remain valid registry declarations but are deliberately not
frozen: AILIG-G 0.3 does not yet provide equivalent end-to-end frontend support
for them. No descriptor-only type can enter the frozen contract implicitly.

## Promotion rule

The registry freeze candidate is `ready` only while all vectors:

1. compile and execute in Python;
2. compile and execute in Rust;
3. produce the declared value, type and operation trace;
4. produce no open blocker in the canonical checked-in evaluation;
5. retain exact vector, registry, body and receipt identities.

The gate freezes only this subset. It does not promote the remaining language
type registry, other profiles, or `Result` construction and propagation.

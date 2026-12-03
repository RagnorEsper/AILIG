# AILIG Profile Compatibility Freeze 0.3

Status: normative profile freeze; implemented by machine-readable compatibility matrix and independent Python/Rust conformance.

## Purpose

This document freezes the **supported semantic subset** shared by the four normative
profiles: `pure`, `hosted`, `systems`, and `freestanding`.

The freeze is deliberately conservative. It does not claim that every feature
declared as profile-compatible in the type or operation registries is ready for the
Developer Preview. Profile-specific extensions remain fail-closed until promoted by
their own normative work.

The machine-readable authority is
`PROFILE_COMPATIBILITY_MATRIX_0_3.json`.

## Authority inputs

The compatibility matrix is derived from:

- `LANGUAGE_PROFILE_REGISTRY_0_2.json`;
- `LANGUAGE_TYPE_REGISTRY_0_3.json`;
- `OPERATION_REGISTRY_0_3.json`.

The profile registry continues to define the four profile identities and dependency
relationships. The type and operation registries define what may exist. This freeze
defines the subset that is actually promised by the first shared profile contract.

## Frozen shared core

The frozen primitive types are:

`bool`, `u8`, `u16`, `u32`, `u64`, `u128`,
`i8`, `i16`, `i32`, `i64`, and `i128`.

The frozen constructors are:

`array`, `bytes`, `string`, `tuple`, `record`, `variant`, `option`,
`result`, and `function`.

Frozen operations are exactly the union of the operation-registry admission sets
`structured_block_0_3` and `structured_terminator_0_3`. Every frozen operation:

- is declared for all four normative profiles;
- has no external effect;
- is already inside the structured CIR 0.3 executable surface.

The frozen shared core therefore carries no ambient or external effect.

## Explicitly deferred types

The following declared types/constructors are outside this freeze:

- primitives: `unit`, `f32`, `f64`, `char`, `address`;
- constructors: `slice`, `reference`, `pointer`.

This is intentional. In particular, this freeze does **not** close the separate
`char`, `floating-point`, or `reference-pointer-slice` gaps.

## Profile-specific extensions

The first freeze adds no profile-specific type, operation, or effect to the shared
core.

- `pure`: only the shared core is frozen. Legacy `result.return` remains outside
  the structured 0.3 surface.
- `hosted`: file/network and memory-lifecycle operations remain declared but
  deferred. Process and clock APIs remain part of the separate
  `hosted-capability-abi` gap.
- `systems`: memory unsafe/volatile and MMIO operations remain declared but
  deferred together with the `systems-effects` and
  `reference-pointer-slice` gaps.
- `freestanding`: inherits the frozen shared core and the systems profile relation,
  while startup, linker, target and panic/backend contracts remain separately gated.

A declared operation being legal for a profile is not equivalent to being frozen.

## Embedding rule

A narrower profile keeps the same shared-core semantics when embedded into a profile
that transitively requires it.

The frozen relation is:

- `pure -> pure, hosted, systems, freestanding`;
- `hosted -> hosted`;
- `systems -> systems, freestanding`;
- `freestanding -> freestanding`.

No implicit authority is gained by embedding. Profile-specific effects require
separate explicit promotion and capability contracts.

## Fail-closed rules

Validators must reject a compatibility matrix when:

- profile identities or dependency edges drift from the profile registry;
- a frozen type is not declared for every normative profile;
- a frozen operation is not exactly in the two frozen admission sets;
- a frozen operation carries an effect or lacks one of the four profiles;
- the frozen/deferred type partition is incomplete or overlapping;
- a profile omits a declared-but-unfrozen operation from its deferred set;
- the embedding relation does not match transitive profile requirements.

## Developer Preview interpretation

This freeze closes only the architectural question **which subset is supported in
each of the four profiles today**.

It does not declare the Developer Preview complete. Remaining semantic gaps and P0/P1
gates continue to block broader claims until they have independent evidence.


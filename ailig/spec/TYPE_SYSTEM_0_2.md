# AILIG Type System 0.2

Scope note (M0, 2026-11-01): this versioned design is not an inventory of every
later executable layer. Consult the current profile freeze and
[consolidated reference](../../docs/AILIG_LANGUAGE_REFERENCE.md) for implemented
types, runtime integration and remaining gaps; historical future-tense statements
below do not revoke subsequent implementations.

Status: normative draft; registry and canonical structural descriptors implemented
independently in Python and Rust. Integration into executable CIR modules is pending.

The machine-readable source of primitive types, constructors, profile availability,
numeric behavior, layout rules, and limits is `LANGUAGE_TYPE_REGISTRY_0_2.json`.

## Invariants

- No implicit numeric conversions.
- Integer arithmetic is checked by default. Wrapping and saturation are distinct,
  explicit operations.
- Logical integer widths never depend on the host.
- `address` is target-bound and unavailable to `pure` and `hosted`.
- Uninitialized values are forbidden unless a typed systems operation establishes and
  proves an initialization transition.
- Semantic record identity is independent of source field presentation. Physical
  layout is a separate target-bound decision.
- References are safe typed values. Raw pointers exist only in `systems` and
  `freestanding` and require a bounded unsafe context for dereference.
- Allocation is not implied by a type constructor.
- Effects belong to function types and are part of compatibility.

## Floating point

Floating point is registered but has no implicit portable semantics. A module using
`f32` or `f64` must select one declared mode:

- `strict-ieee`: specified IEEE behavior with constrained optimization;
- `reproducible-soft`: software-defined deterministic behavior;
- `target-native`: target behavior, excluded from portable deterministic claims.

NaN payloads do not contribute to portable semantic identity.

## Structural constructors

Arrays are fixed-size values. Slices are unsized views and need storage elsewhere.
Records use named fields; variants use named cases. `option` and `result` are ordinary
tagged types, not compiler exceptions. Functions declare parameter/result types, ABI,
and their complete effect set.

## AI and human forms

Canonical CIR represents types as normalized structural nodes with stable identities.
AILIG-G may provide aliases and concise syntax, but aliases are resolved before
canonical identity. Diagnostics retain both the source alias and normalized type.

`ailig.language-type-descriptor/0.2` is the executable interchange contract. It
supports the constructors `primitive`, `array`, `slice`, `option`, `tuple`, `record`,
`variant`, `result`, `reference`, `pointer`, and `function`. Every complete descriptor
is content-addressed by `type_sha256`; Python and Rust must emit identical canonical
bytes and identity for the same node.

Named record fields and variant cases are sorted and unique in CIR. Function effects
are likewise sorted and unique. Nesting, element count, profile-specific pointer,
slice, address, effect, and ABI constraints are fail-closed. The human grammar may
accept friendlier presentation order later, but lowering must normalize it before
producing this descriptor.

## Compatibility

Type compatibility is exact unless an explicit, checked conversion operation exists.
Function compatibility includes ABI and effects. Layout compatibility never follows
from semantic record compatibility without an explicit layout contract.

## Next integration gate

The next gate binds these descriptors into CIR 0.2 declarations and operation
signatures. A module will reference descriptor identities instead of free-form type
strings, and both validators must reject unresolved or profile-incompatible identities.

The first half of that gate is implemented as
`ailig.typed-module-interface/0.2`; see `TYPED_MODULE_INTERFACE_0_2.md`. Executable
operation bodies remain the next step.

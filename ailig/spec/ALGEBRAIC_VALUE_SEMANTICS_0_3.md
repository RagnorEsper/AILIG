# AILIG Structural and Algebraic Value Semantics 0.3

Status: normative value, structured CIR and AILIG-G source layer; independent
conformance execution remains active.

Consolidation note (M0, 2026-11-01): this document did not itself promote the
constructors into the original pure freeze. The later
`PROFILE_COMPATIBILITY_FREEZE_0_3.md` and its JSON matrix now include these
constructors and their admitted operations in the shared core. Historical
promotion requirements below must be read with that later authority.

## Scope

This contract defines canonical runtime values for the existing recursive
`array`, `record`, `tuple`, `variant` and `option` type descriptors. It deliberately does not
promote these constructors into the initial executable pure freeze. Promotion
requires typed structured CIR operations, independent Python/Rust execution and
lossless AILIG-G source conformance.

## Canonical array values

An array value is a JSON array whose length is exactly the descriptor's `length`.
Every position is validated recursively against the single `element` type. The
length is semantic: shorter and longer values both fail closed.

```json
[1, 2, 3]
```

## Canonical record values

A record value is a JSON object containing exactly the names declared by the
descriptor's sorted `fields`. Missing and ambient fields fail closed. Each field
value is validated recursively against its declared type; source order never
changes semantic identity because canonical serialization sorts object keys.

```json
{"count":42,"label":"ready"}
```

## Canonical tuple values

A tuple value is a JSON array whose length is exactly the number of descriptor
`elements`. Position is semantic and each element is validated recursively
against the type at the same index.

```json
[42, "ready"]
```

There are no omitted, named or ambient tuple fields.

## Canonical variant values

A variant value contains exactly a declared case name and its payload:

```json
{"case":"ready","value":42}
```

The selected name must occur in the descriptor's sorted `cases`; only the
selected payload type is validated. Unknown cases, missing payloads and ambient
metadata fail closed.

## Canonical option values

An option is exactly one of:

```json
{"case":"none"}
{"case":"some","value":42}
```

`none` cannot carry a payload. `some` must carry one value validated
recursively against the descriptor's `value` type. Option is not encoded as
null because null would erase the distinction between absence and a future
explicit nullable payload.

## Determinism and composition

All five forms use ordinary canonical JSON values, contain no hidden runtime
state and share the language maximum nesting depth of 128. Product and sum
types compose recursively with bounded strings, bytes, Result and one another.

Python and Rust consume
`conformance/algebraic_values_0_3.json`. Both implementations must accept all
positive vectors and reject all negative vectors before CIR admission advances.

## Structured CIR gate

Structured CIR 0.3 defines typed construction, inspection and extraction through
`tuple.make`, `tuple.get`, `variant.make`, `variant.is-case`,
`variant.case-value`, `option.none`, `option.some`, `option.is-some` and
`option.some-value`. Python and Rust linked executors share the same canonical
representations and semantic-width accounting.

Tuple selectors are statically bounded by the descriptor. Variant selectors
must name a declared case. Wrong-case variant or option extraction is a
structured execution failure. Matching remains explicit control flow; there is
no implicit exception or unwinding.

## AILIG-G projection

The human/agent source grammar projects descriptors without aliases:

```ailig
tuple<u64,bool>
variant<failed:string<16>,ready:u64>
option<u64>
```

Variant cases remain unique and lexicographically sorted. Operation selectors
are explicit operands in source and explicit `selector` members in CIR:

```ailig
let pair:tuple<u64,bool> = tuple.make number flag
let first:u64 = tuple.get 0 pair
let tagged:variant<failed:string<16>,ready:u64> = variant.make ready first
let absent:option<u64> = option.none
```

Both frontends must compile these forms to byte-identical canonical CIR.

## Aggregate promotion evidence

Arrays and records are admitted as general semantic values in structured pure CIR.
The operations `array.make/get` and `record.make/get` provide typed construction
and projection with static bounds or field selection. Python and Rust independently
validate and execute them, account for semantic width, and produce identical
receipts.

AILIG-G projects the descriptors losslessly:

```ailig
array<u64,3>
record<count:u64,label:string<16>>
```

The hash-bound source corpus covers both forms together with tuple, variant and
option, and its transactions are checked byte-for-byte across the two runtimes.
Physical memory layouts do not define these semantic values; layout remains an
explicit systems/freestanding lowering concern.

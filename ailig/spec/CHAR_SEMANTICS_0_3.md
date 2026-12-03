# AILIG Unicode Scalar `char` Semantics 0.3

Status: normative R1 semantics; Unicode scalar values, canonical literals, comparisons and explicit scalar conversions are defined for Python/Rust conformance.

## Purpose

`char` is AILIG's Unicode scalar value type. It represents exactly one Unicode
scalar value, not a byte, UTF-16 code unit, grapheme cluster, locale-dependent
character, or arbitrary string.

This specification defines the complete bootstrap semantics required to move
`char` from `declared-only` to executable 0.3 semantics.

## Value domain

The mathematical domain is:

- U+0000 through U+D7FF; and
- U+E000 through U+10FFFF.

The surrogate range U+D800 through U+DFFF is excluded.

The canonical CIR/runtime representation is a JSON string containing exactly one
Unicode scalar value.

No normalization is performed. Canonically equivalent Unicode sequences are not
interchangeable as `char` values because a `char` contains one scalar only.

## Semantic width

The semantic runtime width of `char` is exactly 4 bytes, corresponding to its
Unicode scalar number domain. This is a language accounting width, not an assertion
about host-language string representation or UTF-8 byte length.

## AILIG-G literal

AILIG-G 0.3 uses:

`char"JSON-string-content"`

The substring beginning at the first quote is parsed using JSON string escaping.
It must decode to exactly one Unicode scalar value.

Examples:

- `char"A"`
- `char"é"`
- `char"😀"`
- `char"\n"`
- `char"\u0041"`

Formatting is deterministic and lossless with respect to the validated source
spelling. Distinct valid JSON escape spellings may compile to the same canonical
scalar value; CIR/runtime identity is determined by the decoded Unicode scalar, while
source maps remain bound to the exact source bytes.

An empty value, more than one scalar, or a surrogate is invalid.

## Operations

The normative 0.3 operations are:

- `const.char: () -> char`
- `char.eq: (char,char) -> bool`
- `char.lt: (char,char) -> bool`
- `char.le: (char,char) -> bool`
- `char.gt: (char,char) -> bool`
- `char.ge: (char,char) -> bool`
- `char.to-u32: (char) -> u32`
- `char.from-u32: (u32) -> option<char>`

Ordering is by Unicode scalar number.

`char.to-u32` returns the exact scalar number.

`char.from-u32` is total:

- returns `some(char)` for a valid scalar number;
- returns `none` for a surrogate or a value greater than U+10FFFF.

It never silently substitutes U+FFFD.

## Explicit non-semantics

The core `char` type defines no implicit:

- Unicode normalization;
- case conversion or case folding;
- locale-sensitive ordering;
- grapheme segmentation;
- Unicode category/property lookup;
- UTF-8/UTF-16 code-unit indexing.

Those features, if added, are libraries or separately versioned operations.

## Profile status

The semantics are profile-compatible across `pure`, `hosted`, `systems`, and
`freestanding`.

This specification does not itself amend the already frozen
`PROFILE_COMPATIBILITY_MATRIX_0_3.json`; `char` may be implemented and normative
while remaining outside that first frozen Developer Preview subset. A later profile
freeze revision may promote it explicitly.

## Conformance

Python and Rust must agree on the shared
`conformance/char_semantics_0_3.json` vectors, structured execution and AILIG-G
compilation. Invalid scalar numbers and invalid source literals must fail closed.


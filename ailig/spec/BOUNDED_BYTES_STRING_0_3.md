# AILIG bounded bytes and string 0.3

Status: normative design gate for the next executable language increment.

## Goals

AILIG needs binary data and Unicode text in every profile without implicit heap
allocation, locale dependence, host string semantics, or an unbounded value hidden
from resource accounting. `bytes<N>` and `string<N>` are immutable values whose
maximum encoded payload is part of their structural type identity.

`N` is an unsigned integer in `0..=1048576` during the bootstrap. A target may impose
a lower limit and must report it before compilation. Increasing this ceiling is a
versioned resource-policy change, not a silent implementation detail.

## Values and invariants

- `bytes<N>` contains a sequence of `0..=N` octets.
- `string<N>` contains Unicode scalar values encoded as shortest-form UTF-8 using at
  most `N` bytes.
- Invalid UTF-8, surrogate code points, overlong encodings and values above U+10FFFF
  are invalid before execution.
- Equality compares bytes. String ordering and locale-sensitive operations are not
  part of 0.3.
- Values are immutable and contain no ambient pointer, allocator or host handle.
- A value's live-cost is its capacity plus a fixed target-described length field;
  runtimes must not account only for the currently occupied bytes.

The canonical structural nodes are:

```json
{"kind":"bytes","max_bytes":4096}
{"kind":"string","max_utf8_bytes":4096,"normalization":"none"}
```

Normalization is deliberately `none`: AILIG preserves the supplied Unicode scalar
sequence and never changes identity through implicit NFC/NFD conversion. Libraries
may expose explicit normalization later.

## Canonical interchange

Canonical JSON represents a byte value as an object with unpadded RFC 4648 base64url:

```json
{"bytes":"AAH_fw"}
```

A string value is a JSON string after strict scalar/UTF-8 validation. JSON escaping
does not affect semantic identity because canonicalization hashes decoded values and
re-emits the repository's canonical JSON encoding.

AILIG-G literals use JSON-compatible quoted strings. A byte literal uses
`bytes"<unpadded-base64url>"`; escapes or alternate alphabets are not accepted in
the bootstrap, preventing multiple spellings of the same binary value.

## Pure operations

The first closed operation set is:

- `const.bytes`, `const.string`;
- `bytes.length`, `string.byte-length` returning `u64`;
- `bytes.eq`, `string.eq` returning `bool`;
- `bytes.concat`, `string.concat`, valid only when the result capacity is at least
  the sum of the operand capacities.

The capacity rule makes concatenation total: it cannot allocate or fail at runtime.
Slicing, Unicode scalar iteration, parsing and conversion are deferred until they can
return an explicit `Result` rather than trap or silently replace invalid data.

## Profile lowering

- `pure`: semantic bounded value; no allocation effect.
- `hosted`: may be borrowed by an effect adapter for the duration of one call, but
  ownership never transfers implicitly.
- `systems` and `freestanding`: target layout is `{length, data[N]}` with padding,
  alignment and integer width supplied by the target descriptor. Semantic hashing is
  independent of layout and endianness.

No implicit conversion exists between string, bytes, arrays, pointers or host text.
Explicit UTF-8 encode/decode operations will return `Result` in a later increment.

## Promotion gates

1. independent Python and Rust validators reject every non-canonical encoding;
2. parser, semantic IR, CIR, linked executor and project builds preserve identities;
3. differential tests cover empty, ASCII, multibyte, NUL and maximum-boundary values;
4. malformed UTF-8/base64url and capacity overflow fail before execution;
5. execution limits charge declared capacity consistently in both runtimes;
6. a multifile packaged program executes after sources and store are removed;
7. freestanding layout vectors are frozen before any ABI stability claim.

# Experimental primitive codecs for modeled memory 0.4

Status: experimental extension to the existing memory value program. It adds
no opcodes, authority, host pointer dereference or ambient allocation.

The value executor supports `bool`, `char`, all fixed-width signed/unsigned
integers through 128 bits, `f32`, and `f64`, recursively in its existing arrays
and semantic records. Existing plan, lifetime, loan, bounds, initialization,
padding, allocation-capability and target checks remain mandatory.

| Type | Size and semantic alignment | Byte representation |
| --- | --- | --- |
| bool | 1 | exactly 0 or 1 |
| char | 4 | unsigned Unicode scalar value |
| iN/uN | N/8 | N-bit two's complement / unsigned binary |
| f32/f64 | 4 / 8 | exact IEEE encoding from canonical bits object |

Every multi-byte primitive uses the explicit target endianness. Size/alignment
must match the declared layout, and alignment must fit the declared target.
These semantic layouts do not assert compatibility with a platform C ABI.

Integer encoders reject out-of-range values and booleans; there is no truncation.
Char encoders and decoders reject surrogates and values above U+10FFFF. Float
encoders and decoders reject noncanonical NaN encodings, preserving canonical
NaN, infinities, subnormals and signed zero exactly. No host float arithmetic is
used. Record padding remains zero and is validated on reads.

Existing structured memory scheduling and the bounded SSA fixed-point adapter
consume the same codecs. Conformance includes an actual hosted structured
module reading 7 and 9 from declared region bytes, adding them with reproducible
f32/f64 arithmetic and writing 16 back, for little/big endian targets, with
identical Python/Rust receipts. The existing prohibition on temporal memory in
the pure profile remains in place; a pure source module is explicitly embedded
in a hosted CIR interface for this test.

"Physical" here describes a modeled byte layout in owned interpreter buffers.
It does not mean reading or writing arbitrary memory in the user's operating
system. First-class references, pointer escape, ABI/native backends and systems
unsafe operations still require separate integration and promotion evidence.

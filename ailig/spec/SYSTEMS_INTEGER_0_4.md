# Experimental systems integer extension 0.4

Status: experimental executable extension; not a shared-core promotion.

The extension adds 430 operations for u8/u16/u32/u64/u128 and i8/i16/i32/i64/i128.
It is separately admitted by `systems_integer_0_4`; the 141-operation shared freeze
does not grow. Source support is the existing pure AILIG-G 0.3 structured/bounded
projection. Declared availability in other profiles is not a native-code backend.

## Operations and signatures

- `T.and`, `.or`, `.xor`: `(left:T,right:T)->T`; `.not`: `(value:T)->T`.
  Operations act on the exact finite two's-complement bit representation.
- `T.shl`, `.shr`: `(left:T,right:u32)->T`, count strictly smaller than width.
  Left shifts discard high bits. Signed right shift propagates sign; unsigned
  right shift inserts zero. Invalid counts fail, not mask or wrap.
- `T.rem`: `(left:T,right:T)->T`; quotient truncates toward zero, remainder has
  dividend sign or is zero. Zero divisor fails. MIN % -1 is zero without checked
  division overflow; this does not change existing checked division semantics.
- `T.add.wrapping`, `.sub.wrapping`, `.mul.wrapping`: exact mathematical operation
  followed by modulo 2^width and signed reinterpretation where applicable.
- `T.add.saturating`, `.sub.saturating`, `.mul.saturating`: exact operation then
  clamping to T bounds, without intermediate fixed-width overflow.
- `T.to-U.checked`, `.wrapping`, `.saturating`: `(value:T)->U` for every pair of
  integer types, including identical types. Checked conversion fails outside U;
  wrapping reduces modulo U width; saturating clamps to U range.

No implicit conversion, allocation, authority or host I/O. All operands must be
actual integers in range (booleans/floats are rejected). Unary operations have no
second input in CIR. Ports and output descriptors must match exactly. No fallback
for unsupported opcodes or unknown conversion modes.

Python uses arbitrary-precision integer arithmetic; Rust independently uses
num-bigint and signed remainder. CIR validation, bounded/structured interpreters,
linked calls, parsers and formatters recognize the family. Resource requirements
continue to count each operation and its typed live values; no guarantee of hard
CPU cost independent of width is claimed.

Tests cover every operation in source round-trip and differential transaction
execution, boundary cross products, 128-bit overflow/conversions, invalid counts,
zero divisors and incorrect port types. Raw test-file existence is not CI evidence.
The standalone CLI conformance command accepts at most 4096 cases; it is not an
authority-bearing program API or a hardened untrusted network service.

M1 remains incomplete until its named/recursive types, indirect dispatch, source
control flow, long-lived execution and profile projections meet the roadmap gates.

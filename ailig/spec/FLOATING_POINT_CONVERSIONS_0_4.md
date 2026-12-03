# Reproducible float classification and conversions 0.4

Status: normative core extension for reference execution.

This extends `FLOATING_POINT_REPRODUCIBLE_0_4.md` without altering the frozen
141-operation shared core. All opcodes
are explicitly `float.soft.f32.<suffix>` or `float.soft.f64.<suffix>` and are
available in the bounded and structured explicit extension admission sets.

Every operation here takes a single port named `value` and produces `value`.
Float values use the existing exact canonical `bits` object. There are no
implicit conversions, native float intermediates, host rounding modes or casts.

| Suffix | Input | Result | Rule |
| --- | --- | --- | --- |
| `is-nan`, `is-infinite`, `is-normal`, `is-subnormal`, `is-zero` | opcode float width | bool | exact IEEE encoding classification |
| `is-finite` | opcode float width | bool | zero, subnormal or normal |
| `is-sign-negative` | opcode float width | bool | sign bit, including negative zero; canonical NaN is positive |
| `to-f32`, `to-f64` | opcode float width | suffix width | exact rational value rounded once, nearest/even; signed zeros/infinities preserved and NaN canonicalized |
| `from-T` | T | opcode float width | exact integer rounded once, nearest/even |
| `to-T-checked` | opcode float width | T | truncate exact rational toward zero, then range check |

`T` is one of `i8/i16/i32/i64/i128/u8/u16/u32/u64/u128`. The port's declared
type must match exactly. A same-width float conversion is allowed and preserves
every canonical encoding. Narrowing overflow produces signed infinity; gradual
underflow preserves sign even when the result is zero. Widening is exact.

Integer conversion rejects NaN and both infinities. The truncated result must
fit the destination; there is no saturation or modular wrapping. Thus -0.75
converts to unsigned zero, while -1 fails. These operations are pure-partial:
failure terminates the execution receipt, like existing checked integer
arithmetic; it is not implicitly converted to an Option or Result value.
Arguments are validated before execution. Integer input booleans are invalid.

## Bounded decimal source literals

`f32dec"0.1"` and `f64dec"0.1"` are explicit source literals. Their declared type
must match the prefix. The compiler converts the exact decimal rational once to
canonical float bits using nearest/even, without a host float intermediate.
The CIR still contains `const.f32`/`const.f64` with bits, never a JSON decimal.
Original spelling survives the existing formatter; semantic identity uses bits.

The ASCII grammar is `-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]*))?`.
Text is at most 128 characters and the explicit decimal exponent is in
[-5000,5000]. Those limits are checked before large power construction. NaN/inf
spelling, separators, whitespace, leading plus and leading zeros are invalid.
Overflow yields signed infinity; underflow and explicit -0 preserve the sign.
These are compile-time literals, not an unbounded runtime parsing operation.

Runtime decimal formatting and physical memory access remain separate contracts.

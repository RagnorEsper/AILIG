# AILIG reproducible floating point 0.4

Status: normative core extension for reference execution; release acceptance requires exact-head CI.

This document describes the implemented `reproducible-soft` extension. It replaces
older proposal notes in this file. The extension does not change the frozen shared
core of 141 effect-free operations or declare Developer Preview complete.

## Versions, mode and admission

The existing human frontend remains AILIG-G 0.3. Explicit extension operations are in
`soft_float_bounded_0_4` and `soft_float_structured_0_4` admission sets. Their
opcodes are `float.soft.f32.<suffix>` or `float.soft.f64.<suffix>`. Opcode, type,
operands and result bits participate in canonical identity; no environment flag
may silently switch them to native hardware arithmetic.

The separate closed numeric program IR uses schema `ailig.soft-float-program/0.4`,
an explicit `mode: reproducible-soft`, a width of 32 or 64 and `float.soft.<op>`.
It is not an alternative spelling of the structured CIR artifact.

The type registry lists required explicit mode names; it does not grant a backend
implementation for every name. Backend availability is defined here.

Only this software mode is executable. `strict-ieee` and `target-native` modes
are unsupported and must be rejected. Registry declarations do not grant an
unsupported backend permission to execute an operation. Reference interpreters
support the extension; this does not supply a native/freestanding backend.

## Canonical values

A float value is an object with exactly one member, `bits`, containing 8 or 16
lowercase hexadecimal digits according to its declared type. Digits represent
the IEEE binary32/binary64 encoding, most significant digit first. This transport
is independent of host endianness. Native JSON floating numbers remain forbidden.

| Type | +0 | -0 | +infinity | -infinity | canonical NaN |
| --- | --- | --- | --- | --- | --- |
| f32 | 00000000 | 80000000 | 7f800000 | ff800000 | 7fc00000 |
| f64 | 0000000000000000 | 8000000000000000 | 7ff0000000000000 | fff0000000000000 | 7ff8000000000000 |

All finite encodings, signed zeros and infinities preserve their bits. Only the
positive quiet NaN above is accepted in a serialized language value. Other NaN
payloads, negative NaNs and signaling encodings are rejected at typed argument,
literal, composite-value and modeled-memory read/write boundaries. The low-level
arithmetic library has a separate explicit normalizer for external raw bits;
that utility does not weaken validation of language artifacts.

Every operation producing NaN returns the canonical NaN, including `neg` and
`abs` of NaN. There are no observable NaN payload, exception-flag or trap modes.

## Arithmetic and rounding

Finite operands denote exact rationals. Each arithmetic operation calculates
its mathematical rational result and rounds exactly once to the declared width,
round-to-nearest with ties to even (RNE). Python uses integer fractions; Rust
uses independently implemented BigInt/BigRational arithmetic. Native floats are
not intermediates in either soft implementation.

| Type | Fraction bits | Precision including hidden bit | Bias | Smallest normal exponent | Subnormal quantum |
| --- | --- | --- | --- | --- | --- |
| f32 | 23 | 24 | 127 | -126 | 2^-149 |
| f64 | 52 | 53 | 1023 | -1022 | 2^-1074 |

Rounding happens after each operation. There is no reassociation, implicit FMA,
flush-to-zero or denormals-are-zero. Overflow rounds to signed infinity;
underflow is gradual and preserves the sign when it rounds to zero. Ties at
normal/subnormal boundaries use the same even-significand rule.

Supported arithmetic is `add`, `sub`, `mul`, `div`, `neg`, `abs`. Binary operands
must have exactly the opcode width. All arithmetic results have that width.

Special cases:

- NaN operands produce canonical NaN.
- Opposite infinities in addition, same infinities in subtraction, zero times
  infinity, zero divided by zero and infinity divided by infinity produce NaN.
- Finite nonzero divided by zero produces signed infinity.
- Finite divided by infinity produces signed zero.
- Multiplication/division use XOR of operand signs, including zero results.
- Exact additive cancellation produces +0; adding two -0 operands produces -0.
- Subtraction has the semantics of adding the sign-negated second operand.
- `neg` flips the sign and `abs` clears it, except NaN remains canonical.

FP overflow and division by zero follow these rules; they do not use the failure
semantics of checked integer arithmetic.

## Comparison and classification

`eq`, `ne`, `lt`, `le`, `gt`, `ge` return bool. All ordered comparisons and `eq`
are false if either operand is NaN; `ne` is true in that case. +0 and -0 compare
equal numerically although their canonical byte identities differ. Total order
and payload-based comparisons are not defined.

Unary predicates return bool: `is-nan`, `is-infinite`, `is-finite`, `is-normal`,
`is-subnormal`, `is-zero`, `is-sign-negative`. Finite includes zero/subnormal.
The sign predicate observes -0 and is false for the positive canonical NaN.

## Explicit conversions and source literals

`FLOATING_POINT_CONVERSIONS_0_4.md` defines the complete implemented conversion
contract. `to-f32`/`to-f64` round once with RNE, preserving signed zero/infinity
and canonicalizing NaN. `from-T` converts any declared fixed-width integer type
through 128 bits with one RNE rounding. `to-T-checked` truncates toward zero and
then checks destination range; NaN, infinity and overflow fail without saturation
or wrapping. There are no implicit casts.

`f32bits"3f800000"` and `f64bits"3ff0000000000000"` are exact bit literals.
`f32dec"0.1"` and `f64dec"0.1"` convert exact ASCII decimal rationals once during
compilation. Decimal text has at most 128 characters and an explicit exponent
in [-5000,5000]; grammar and rejection cases are in the conversion contract.
Both spellings compile to `const.f32`/`const.f64` with canonical bits, never a
JSON floating number. Source/transaction hashes preserve spelling while the
CIR constant identity uses the resulting bits.

Runtime decimal formatting/parsing, min/max, remainder, square root, FMA and
transcendental functions are not registered by this extension.

## Structured values, modeled memory and resources

Parameters, constants, return values, branches, joins and linked calls carry
f32/f64. Composite values recurse through existing type validators. Semantic
live-value capacity charges 4 bytes for f32 and 8 for f64, recursively within
containers. Existing operation, call-depth, block and execution limits apply.
These counters are logical capacities, not measurements of resident RAM or VRAM.

`MEMORY_PRIMITIVE_CODECS_0_4.md` specifies exact target-endian byte encoding in
owned modeled regions, including arrays/semantic records, zero padding and strict
NaN validation. The structured SSA/temporal adapter reads float values from
bytes, executes arithmetic and writes results back with matching Python/Rust
receipts. Temporal memory remains unavailable in the pure profile: the memory
integration explicitly embeds a pure source module in a hosted CIR interface.
This provides neither ambient allocation nor arbitrary OS-pointer access.

The closed numeric program IR has at most 64 arguments and 128 operations. It
records every result, hashes the program/receipt and reports logical value bytes.
Its limits do not replace structured runtime or host process resource contracts.

## Conformance and promotion

The shared expected corpus covers rounding and IEEE special cases. Full language
pipeline tests exercise f32/f64 literals/parameters, comparisons, branches, calls,
composites, modeled byte layouts, negative modes/types/NaNs and resource rejection.
Receipts for successful transactions are compared in their entirety across the
independent Python and Rust implementations.

`python -m ailig.float_native_differential_0_4` adds a bounded independent oracle
campaign. The separately compiled native-float helper imports no AILIG arithmetic.
Seed 20261028 generates 11352 cases, including a special-value Cartesian corpus
and 5000 random cases per width. Every Python rational result and every Rust
rational trace value is compared to native arithmetic with canonical NaN; full
Python/Rust numeric receipts also match. Reports bind source revision, input/output
hashes and host platform. This proves the tested host environment, not every CPU.
The package workflow repeats the campaign on Linux GNU and Windows MSVC.

The normative scope is precisely the registered reproducible-soft extension,
not every mathematical function or every hardware backend. The separate
141-operation shared core remains unchanged. The four-profile conformance corpus
executes every one of the 82 float opcodes in each profile (328 combinations),
24 literal cases and 24 noncanonical-NaN/resource failures, comparing complete
Python/Rust outcomes. Profile embedding changes type identities, not literal data,
and confers no host capabilities. The human frontend remains pure; the CIR admits
this effect-free extension in all four profiles.

Release acceptance requires all five existing workflows and the package/native
campaign on the exact final revision. Missing, failed, skipped or stale required
evidence blocks release acceptance even when this contract is classified normative.
Closing this numerical semantic gap does not close the other semantic gaps,
promote Developer Preview, or promise full IEEE exception modes/libm functions.

# AILIG fixed-width integer semantics 0.3

Status: normative R1 promotion; acceptance remains exact-head CI gated.

## Scope

This contract defines the pure-profile semantics of the closed integer family:

- unsigned: `u8`, `u16`, `u32`, `u64`, `u128`;
- signed: `i8`, `i16`, `i32`, `i64`, `i128`.

No implicit numeric conversion, promotion, truncation, sign extension or reinterpretation is permitted. Operands and results of every arithmetic or comparison operation have one identical declared integer type.

## Canonical values

A canonical integer value is a JSON integer, never a JSON string or floating-point number.

For width `N`:

- `uN` accepts exactly `0 <= value <= 2^N - 1`;
- `iN` accepts exactly `-2^(N-1) <= value <= 2^(N-1) - 1`.

Validators must reject booleans even on hosts where booleans are integer subclasses. Values outside the declared range are invalid at every boundary: constants, arguments, block parameters, operation inputs, returns, traces and receipts.

JSON transport is semantic, not dependent on the host's IEEE-754 number representation. Implementations must parse the source lexeme or arbitrary-precision integer exactly before range validation. A consumer that cannot preserve the exact integer must reject the artifact.

## Operations

For every type prefix `T` in the closed family, the pure registry defines:

- `const.T : () -> T`;
- `T.add.checked : (T,T) -> T`;
- `T.sub.checked : (T,T) -> T`;
- `T.mul.checked : (T,T) -> T`;
- `T.div.checked : (T,T) -> T`;
- `T.eq/lt/le/gt/ge : (T,T) -> bool`.

Checked arithmetic is total at the execution boundary: overflow, unsigned underflow, division by zero, and signed `MIN / -1` produce the existing structured execution failure. Host panic, wraparound and undefined behavior are forbidden.

Signed division truncates toward zero. Unsigned division is Euclidean floor division.

Saturating and wrapping modes remain declared by the type registry but are not executable in this R1 milestone. They require separately named operations and conformance before promotion.

## AILIG-G

All closed integer names are valid type expressions. Decimal integer literals are unbounded during parsing and become typed only through the declared output type. Negative literals are accepted only for signed types. Canonical zero is spelled exactly `0`; negative zero (`-0`) and leading-zero spellings such as `00`, `01`, `-00` and `-01` are invalid at the textual boundary and must never be normalized silently. Leading `+`, separators, alternate radices and implicit suffix inference are outside this contract.

The textual frontend must lower operations losslessly to the exact typed CIR opcode. Formatting must preserve the canonical decimal value and declared type.

## Width and resource accounting

The semantic runtime width of `uN` and `iN` is exactly `N / 8` bytes. Width is recursive inside arrays, records, tuples, variants, options and results, with checked accumulation and multiplication.

The recursive formulas are normative: `array = length × element`; `record` and `tuple` are the checked sum of their members; `variant = 1 + max(cases)`; `option = 1 + value`; and `result = 1 + max(ok,error)`. The one-byte addition is the canonical discriminant budget. The shared aggregate vectors bind the nested descriptor in this contract to exactly 37 bytes, and both runtime implementations must derive that value rather than copy it as a constant.

## Required evidence

Promotion and removal of the `narrow-and-wide-integers` gap require all of the following on one exact commit:

1. registry and schema validation for the complete closed family;
2. independent Python and Rust canonical-value validation;
3. static CIR validation and linked execution for every operation and width;
4. lossless AILIG-G parsing, formatting, source maps and transactions;
5. shared boundary vectors for minimum, maximum, overflow, underflow, zero division and signed `MIN / -1`;
6. nested aggregate/algebraic values containing narrow and 128-bit integers;
7. exact parity for success values, structured failures, traces and receipts;
8. Ubuntu/Windows conformance, reproducible Rust builds, canonical round-trip and differential fuzz gates.

The existing `u64` and `i64` behavior is compatibility-critical and must remain unchanged.

## Promotion evidence — 2026-08-29

The corrected candidate commit `df6b9d26e73dabc78ceaba89ef6950ff8fbaeacc` completed the required exact-head evidence set after real GitHub-hosted runner provisioning was restored:

- AILIG conformance: run `33260480893` (Ubuntu and Windows);
- reproducible Rust build: run `33260480891` (Ubuntu and Windows);
- structural canonical round-trip: run `33260480897`;
- structural differential fuzz: run `33260480905`;
- CIR 10k differential fuzz: run `33260480913`.

That candidate evidence authorizes creation of the promotion commit and removal of `narrow-and-wide-integers` from static semantic-gap accounting. The promotion commit itself remains fail-closed: it is not accepted, mergeable as a release claim, or evidence of a promoted feature until the same required workflow set completes successfully on the promotion commit's own exact SHA. A failed, cancelled, missing-runner or `action_required` check invalidates promotion without exception.

Issue #58 tracked the historical pre-runner allocation failure and is closed as an infrastructure incident. Its closure is not semantic promotion evidence.

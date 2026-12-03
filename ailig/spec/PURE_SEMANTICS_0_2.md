# AILIG Pure Semantics 0.2

Status: normative core draft with executable conformance vectors.

This document is the semantic authority for the effect-free AILIG 0.2 bootstrap
core. CIR schemas encode these rules but do not define them. Python, Rust, future
native runtimes, optimizers, and AI tooling are conforming only when they produce
the same observable outcomes for the normative vectors.

## Values and types

`bool` contains exactly `false` and `true`. `i32` and `i64` are mathematical signed
integers restricted respectively to `[-2^31, 2^31-1]` and
`[-2^63, 2^63-1]`. Host word size is irrelevant.

There are no implicit conversions, truthiness, integer/boolean interchange,
uninitialized values, poison values, undefined values, or target-dependent
integers. A port's structural type identity is part of its meaning.

## Operations

- `const.int` produces its declared integer literal after range validation.
- `const.bool` produces its declared boolean literal.
- `arith.add`, `arith.sub`, and `arith.mul` apply mathematical integer arithmetic
  to two operands of one identical integer type. The mathematical result must fit
  that type.
- `cmp.eq` compares two integers of one identical type and returns `bool`.
- `cmp.lt` implements signed mathematical less-than and returns `bool`.
- `value.select(condition, when_true, when_false)` returns `when_true` exactly when
  condition is `true`; otherwise it returns `when_false`. Both alternatives and the
  output have one identical type. This operation is value selection, not control
  flow.
- `result.return` terminates one function body with exactly one value whose type is
  the declared function result.

Argument presentation in canonical CIR 0.2 is name-sorted. That sorting never
changes the semantic `condition/when_true/when_false` roles.

## Evaluation and observability

A function body contains the ordered transitive dependency closure of its selected
entrypoint. Each operation executes exactly once in that topological order. The only
portable observations are success/failure, typed result, operation trace, and the
declared effect sequence. Pure core effects are always empty.

Unreachable declarations are not part of the executable body and cannot change its
hash, result, trace, or effects. Source maps and provenance cannot change semantics.

## Failure semantics

Validation completes before execution. Invalid structure, unresolved identity,
type mismatch, invalid literal, non-topological source, duplicate identity, or
unsupported operation produces no execution receipt.

Integer overflow is a deterministic execution failure. It never wraps, saturates,
traps the host process, produces a partial success receipt, or depends on build
optimization. Pure failures commit no effects.

The 0.2 bootstrap reports these failures through
`ailig.typed-execution-outcome/0.2`. Overflow has the stable pair
`execution/arithmetic_overflow`; message prose and host exception classes are not
semantic.

## Conformance

`conformance/pure_semantics_0_2.json` is normative test data. Every listed source is
compiled through the shared semantic IR into CIR 0.2 and executed by both bootstrap
runtimes. Successful cases require exact type, value, and trace. Failure cases
require the specified stable error class and absence of a success receipt.

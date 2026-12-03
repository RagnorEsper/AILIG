# Bounded arithmetic and selection 0.3

Status: implemented with independent Python/Rust parity.

AILIG 0.3 now admits canonical `u64` and `bool` literals and validates these
primitive values at parameters, constants, traces and returns. The checked arithmetic
operations are `u64.add.checked`, `u64.sub.checked`, `u64.mul.checked` and
`u64.div.checked`. Overflow, underflow and zero division are total structured outcome
failures; host-language wrapping, panic and undefined behavior are forbidden.

Unsigned equality/order operations and eager boolean operations are total.
`value.select condition if_true if_false` requires one shared branch/output type and
is deliberately eager and pure; it is not control flow and cannot suppress failure
in an already evaluated branch. This distinction keeps data selection deterministic
while later structured `branch` provides lazy control flow.

The operation registry owns the normative bounded-body admission set. Parser, CIR
validator, executor and outcome implementation are independently implemented in
Python and Rust and must produce identical interfaces, bodies, traces, failures and
hashes. `examples/bounded_calculator_0_3.ailig` is the first directly executable
numeric application on the source-free portable artifact chain.


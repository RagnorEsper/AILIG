# AILIG bounded typed function body 0.3

Status: normative bootstrap implementation with independent Python/Rust validators.

Scope note (M0, 2026-11-01): the initial closed operation set below is historical
to this bounded-body contract, not the complete current structured surface. The
operation registry admission sets and [consolidated reference](../../docs/AILIG_LANGUAGE_REFERENCE.md)
identify later integer, algebraic, char and floating-point extensions. This note
does not add operations to any versioned contract.

`ailig.typed-function-body/0.3` binds one function from a typed module interface 0.3
to an effect-free SSA body. Parameters and every port reference exact descriptor
hashes. Sources are lexical parameters or earlier operation outputs; the body ends
in exactly one `result.return` matching the declared result type.

The closed initial operation set is `const.bytes`, `const.string`, `bytes.length`,
`string.byte-length`, `bytes.eq`, `string.eq`, `bytes.concat`, `string.concat` and
`result.return`. Constants enforce canonical unpadded base64url or bounded UTF-8.
Concatenation is accepted only when result capacity is at least the sum of operand
capacities, making it total without implicit allocation or runtime overflow.

All operations are effect-free. Calls, slicing, decoding and hosted I/O require later
versioned contracts. The body hash covers its complete interface, parameters and SSA
program. Python-produced bodies must validate through the independent Rust CLI.

# AILIG Typed Function Body 0.2

Status: normative core draft implemented independently in Python and Rust.

`ailig.typed-function-body/0.2` is the first operation-body contract that uses AILIG
0.2 structural type identities. It embeds the exact typed module interface, selects
one declared function, and binds every parameter, input, output, source, and return
to a declared descriptor hash.

## Core SSA rules

- Parameter names are unique and sorted; their ordered types equal the function type.
- Operation identifiers are unique and appear in topological execution order.
- A source is either `param:<name>` or `<operation>:<output>`.
- Sources can only reference parameters or outputs already available.
- Each input has exactly one source or deterministic scalar literal.
- Port names are unique and sorted, and all type hashes resolve in the interface.
- Exactly one `result.return` terminates the body and matches the declared result.
- The complete body is content-addressed by `body_sha256`.

## Initial opcode set

The core accepts `const.int`, `const.bool`, `arith.add`, `arith.sub`, `arith.mul`,
`cmp.eq`, `cmp.lt`, `value.select`, and `result.return`. Their signatures are checked
against structural primitive identities, never textual aliases.

All these opcodes are effect-free. An effectful signature or operation fails closed
until the effect-region contract is implemented.

Integer literals are checked against their declared width. The JSON core transport
envelope is `i64/u64`; full-width `i128/u128` literals will receive a canonical
byte-string encoding instead of depending on host JSON number behavior.

## Deterministic execution

Independent Python and Rust interpreters execute this core with checked integer
arithmetic. Inputs are ordered typed arguments matching the body parameters. Every
successful execution emits `ailig.typed-execution-receipt/0.2`, binding:

- the exact body identity;
- complete typed arguments;
- typed result;
- deterministic operation trace;
- the empty effect set;
- the complete execution identity.

Overflow and malformed inputs fail without a success receipt. Identical bodies and
arguments produce byte-identical receipts in both bootstrap runtimes.

## Next gate

Lower the existing pure AILIG-G subset into the new interface/body pair and make the
public compilation transaction return the 0.2 artifacts alongside the legacy 0.1
projection during migration.

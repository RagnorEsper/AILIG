# AILIG-G structured source 0.3

This frontend gives human authors and language models a canonical textual notation
for the bounded structured CIR. It deliberately coexists with the linear AILIG-G 0.3
frontend while compatibility is validated.

Functions contain sorted `block name(parameters)` declarations. Each block contains
zero or more typed `let` operations followed by exactly one `return`, `jump`, or
`branch condition then target(arguments) else target(arguments)` terminator. `call
callee arguments` lowers to an effect-free `call.pure`. The CIR validator remains the
semantic authority: blocks must be reachable and acyclic; arguments, returns and calls
must match their declared types.

## Fixed-width integers

AILIG-G 0.3 admits the ten primitive integer types `u8`, `u16`, `u32`, `u64`,
`u128`, `i8`, `i16`, `i32`, `i64`, and `i128`. Integer literals use exact
base-10 notation and lower to `const.<declared-type>`; the declared result type must
be one of those integer types. There are no implicit numeric conversions, promotions,
or machine-dependent integer widths.

Each type exposes checked `add`, `sub`, `mul`, and `div` operations and the
`eq`, `lt`, `le`, `gt`, and `ge` comparisons. Arithmetic outside the declared
type domain and division by zero are deterministic execution errors. Signed division
truncates toward zero. Values at the exact 128-bit boundaries remain integer JSON
values in the canonical CIR and transaction representation; fractions, exponents,
negative zero, and values outside the `i128`/`u128` transport domain are forbidden.

Compilation emits the typed interface, structured bodies and linked module. Formatting
is idempotent. The replay-validating source map binds the complete UTF-8 source, module,
linked artifact, and the exact line span of every block, operation and terminator.

The Python and Rust frontends are independent implementations. Conformance requires
exact equality of the interface, every structured body, the linked module, canonical
formatting and source map; tests write exact LF bytes so host newline conversion cannot
weaken source identity.

The total source transaction binds source name/bytes, entrypoint, typed arguments and
all five linked-execution limits. It either returns compilation plus source map and a
total linked outcome, or a structured compilation diagnostic with execution skipped.
Python and Rust independently replay to an identical transaction identity.

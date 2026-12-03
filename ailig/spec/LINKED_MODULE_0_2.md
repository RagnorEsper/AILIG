# AILIG linked module 0.2

Status: normative bootstrap implementation with Python/Rust parity.

A linked module is the minimum executable multi-function unit. It contains the
exact typed interface, one body for every declared function, the sorted exported
entrypoint set and a canonical identity over the complete artifact.

Validation requires:

- bodies exactly cover interface declarations in declaration order;
- every body embeds the exact same interface;
- every `call.pure` target has a linked body;
- the complete call graph is acyclic;
- entrypoints are nonempty exports;
- every child hash and the superior `linked_sha256` remain valid.

Multi-function execution accepts only a linked module. Its receipt binds the
linked identity, entrypoint and canonical arguments, returns one typed value,
records a function-qualified depth-first trace, has no effects, and owns a
canonical `execution_sha256`.

The normative conformance case requires Python and Rust to produce the identical
linked document and execution receipt, including body order, qualified trace,
result and both superior hashes.

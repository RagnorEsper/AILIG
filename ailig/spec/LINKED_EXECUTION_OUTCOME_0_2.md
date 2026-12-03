# AILIG linked execution outcome 0.2

Status: normative bootstrap implementation with Python/Rust parity.

Every bounded execution receives a content-addressed limits document containing
`max_call_depth`, `max_operations`, `max_trace_entries`, `max_argument_bytes` and
`max_live_value_bytes`. Storage is semantic rather than host-dependent:
`bool=1`, `i32=4` and `i64=8` bytes. Argument bytes cover the entry frame; live
bytes cover every active parameter and produced SSA value, including suspended
caller frames. Supported ranges are closed and validators reject booleans,
negative values and oversized limits. Zero is accepted only for argument bytes,
so a parameterless entrypoint can be represented exactly.

The outcome binds the linked module, entrypoint, argument hash and complete limits
document. Success contains the canonical execution receipt. Failure contains only
a stable phase/code pair:

- `validation/invalid_arguments`
- `execution/arithmetic_overflow`
- `resource/call_depth_exceeded`
- `resource/operation_budget_exceeded`
- `resource/trace_budget_exceeded`
- `resource/argument_bytes_exceeded`
- `resource/live_value_bytes_exceeded`

Host messages, exception classes and stack traces are non-semantic and never enter
the outcome identity.

The cross-runtime gate covers success, each resource limit, invalid arguments and
arithmetic overflow, requiring complete document and hash equality.

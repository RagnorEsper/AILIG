# AILIG-G total bounded transaction 0.3

Status: implemented and parity-tested in Python and Rust.

This transaction is the first single public operation from human AILIG-G 0.3 source
to a total bounded execution outcome. It records exact source identity, entrypoint,
raw arguments and resource limit, then embeds the compiled interface, all function
bodies and the source map before executing the selected function.

Compilation diagnostics are data: they produce `status=failed` and execution is
`skipped/compile_failed`. A valid module with no requested function is separately
`skipped/unknown_entrypoint`. Once compilation succeeds, the total execution outcome
retains its own structured validation, argument and resource failures. Therefore an
expected program failure does not erase proof that source compilation succeeded.

`transaction_sha256` canonically binds the complete transaction except itself.
Validation reruns compilation, mapping and execution and requires exact equality.
Python and the independent Rust implementation must emit identical JSON and hashes.


# Async task 0.1

`ailig.async-task/0.1` is an immutable proposed unit of asynchronous work.

The task declares an operation identifier, at most 32 scalar arguments, the exact hash
of a validated `resource-budget/0.1`, an idempotency-key hash, and up to 64 dependencies.
Dependencies are unique and sorted by task hash and each declares one policy:

- `require-success`;
- `require-completion`;
- `optional`;
- `continue-on-failure`;
- `cancel-with-parent`.

Version 0.1 is always `state=proposed`, `authorize=false`, `apply=false`, and
`read_only=true`. It cannot enter a queue, consume a ticket, spawn a process, or claim an
outcome. A later admission contract must bind the complete `task_sha256`, budget,
schedule, capacity decision, and authority independently.

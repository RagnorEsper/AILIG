# AILIG linked execution requirements 0.2

Status: normative bootstrap implementation with Python/Rust parity.

For the current acyclic, pure, linear SSA core, worst-case cost is exact:

- local cost is the number of operations in the body;
- every `call.pure` adds the complete callee operation cost;
- call depth is one plus the maximum child depth;
- trace entries equal executed operations.

Semantic storage widths are host-independent: `bool=1`, `i32=4`, `i64=8` bytes.
`argument_bytes` is the entry frame input size. `peak_live_value_bytes` counts
all parameters and produced SSA values that remain live, plus the complete callee
peak while its caller frame is suspended. Python object overhead, Rust enum size,
allocator metadata and stack implementation are deliberately excluded.

The analyzer computes these values for every exported entrypoint and binds the
sorted results to the linked module through `linked_sha256` and a canonical
`requirements_sha256`. The resulting values can be used directly to construct
the minimum sufficient execution limits.

Loops, recursion, conditional control flow and effects will require new analysis
rules and cannot reuse this exact-cost claim without a versioned specification.

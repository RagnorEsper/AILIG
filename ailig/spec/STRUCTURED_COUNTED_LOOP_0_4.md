# Typed counted loop with explicit fuel 0.4

The counted-loop plan repeats one exported, acyclic structured function. One typed
argument is designated as loop state; the step result must have exactly the same type
and replaces that argument before the next iteration. Other arguments remain loop
invariants.

Both requested iterations and the independent `max_iterations` fuel are u32. Fuel is
limited to 65,536 and the request may never exceed it. Every step executes under the
existing bounded linked limits, so no iteration can evade operation, trace, call-depth
or live-value budgets. Zero iterations preserve the initial state.

The receipt records every input hash, linked execution hash and typed result, plus
consumed/remaining fuel and final arguments. Python and Rust independently validate
and execute the plan and must emit the same canonical receipt.

This construct deliberately adds useful repetition without weakening the acyclic CIR
core. Conditional termination and temporal-memory loop invariants are later layers,
not implicit behavior hidden inside this bounded primitive.

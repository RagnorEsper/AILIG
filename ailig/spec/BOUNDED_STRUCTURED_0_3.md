# Bounded structured control flow 0.3

Status: implemented in the structured CIR and linked executors with Python/Rust parity.

Structured function bodies now accept either typed interface 0.2 or 0.3. Existing
0.2 artifacts retain their bytes, identities and behavior; interface 0.3 activates
the bounded value and opcode rules. The public schema and normative operation
registry contain the union, while semantic validation selects types from the embedded
interface rather than guessing from the opcode.

`branch` is lazy control flow: only its selected target block executes. Edge arguments
must exactly match canonical target parameters, all blocks must be reachable and the
block graph remains acyclic. This differs from eager `value.select`, whose inputs have
already been computed. Tests prove that a non-selected branch containing checked
overflow is not evaluated.

`call.pure` resolves only to a declared, effect-free body in the same linked module.
Arguments/results follow the callee signature, self calls and cyclic call graphs are
rejected, and execution is bounded by call depth, operation, trace, argument-byte and
live-value budgets. Frame capacity includes bounded declarations and is released on
return or block passage.

Python and Rust independently validate and execute the same linked module, producing
identical receipts for called and bypassed paths. This establishes the machine-level
semantics used by the total outcome below and by the future human-source lowering.

The total linked outcome is now implemented as a separate hash-bound envelope. It
distinguishes invalid module, limits, entrypoint, argument, resource, arithmetic and
unexpected execution failures without exposing host exceptions. Validation replays
the linked execution and requires exact equality in both runtimes. Human structured
source syntax and its lowering/source map remain the next gate.

# Fuel-bounded conditional loop 0.4

A conditional loop composes two exported acyclic functions with identical parameter
contracts. `predicate` returns `bool`; `step` returns the exact type of the selected
state argument. The predicate runs before every step.

When it returns false, the outcome is `completed`. At the fuel boundary, the runtime
evaluates it once more without executing another step. A true terminal predicate
produces the explicit `fuel-exhausted` outcome. Exhaustion is therefore neither an
infinite execution nor silently reported as completion.

Fuel is content-addressed, bounded to 65,536, and each predicate/step invocation is
subject to the existing linked-execution budgets. Checks bind input hashes, predicate
receipts, optional step receipts and results. Python and Rust independently produce
the same canonical outcome for completion and exhaustion.

# Fixed-point SSA and physical memory binding 0.4

The SSA memory plan closes the value-flow gap between structured CIR and the
path-selected physical memory executor. Physical `memory.read` results target an
entrypoint parameter or an exact operation input (optionally at one occurrence).
An executed return or operation output supplies each physical `memory.write`.

Execution is a bounded fixed point, never an unbounded retry:

1. execute the unified temporal/physical plan for the current arguments and writes;
2. bind decoded reads to typed SSA destinations;
3. execute structured CIR with those values and select its live memory events;
4. derive typed writes from values actually present in that trace;
5. accept only when arguments, writes and live-path selection are unchanged.

The iteration limit is part of the content-addressed plan and is restricted to
1..16. Oscillation, a disappearing source, ambiguous occurrence, changed path after
the limit, type mismatch or incomplete binding fails closed. The receipt binds the
converged unified receipt, structured execution, read/write bindings and result.

Python and Rust independently validate and execute this transaction and produce
canonically identical receipts. Exact cross-runtime parity, bounded non-convergence
and missing-occurrence negatives are promotion gates for this normative layer.

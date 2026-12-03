# Static temporal join proof 0.4

`ailig.structured-memory-join-proof/0.4` analyzes every path of the validated
acyclic structured CFG instead of observing one concrete execution. It applies
scheduled memory events before and after operations and terminators, descends into
`call.pure`, and waits for every predecessor before processing a join block.

All incoming paths must agree on region lifecycle, initialization and loan state.
The analyzer rejects a mismatch before executing events in the shared block. Every
entrypoint exit must also close active loans and lexical/dynamic regions. Calls and
join states are recorded in a content-addressed proof.

Occurrence counters follow the dynamic trace rules used by the runtime selector.
Python and Rust implement the analysis independently and emit canonically identical
proofs for diamonds and interprocedural authority flow. Both reject divergent joins
and escaping authority, making this artifact normative for acyclic structured CIR.

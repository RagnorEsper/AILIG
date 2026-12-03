# Unified path-selected memory execution 0.4

The unified plan joins a structured temporal schedule with allocation capabilities,
typed access descriptions, initial region bytes and typed write values. Execution does
not run a predeclared all-path physical program. Instead it:

1. executes bounded structured CIR and selects lifecycle events from the actual trace;
2. constructs and validates the exact temporal program for that path;
3. filters allocations, accesses, initial bytes and writes to selected identities;
4. rebuilds and validates the access plan, including layout/alignment/range proofs;
5. rebuilds and executes the typed value program under allocator budgets;
6. emits one receipt binding trace selection, temporal state, physical bytes,
   decoded reads, capability acquisition/revocation and the structured result.

Templates must cover every scheduled `memory.read` and `memory.write`, including
operations that may occur on alternate paths. Only live-path templates reach physical
execution. Python and Rust independently derive canonically identical receipts.

This milestone removes the split between path selection and physical memory. Direct
read injection into SSA ports and deriving write values from live SSA outputs remain
the next integration layer.

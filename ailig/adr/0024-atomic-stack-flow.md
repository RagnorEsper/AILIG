# ADR 0024 · Atomic operations and control flow in the native stack subset

2026-12-15 · Experimental M5 candidate. The [atomic contract](../spec/AILIG_M5_ATOMIC_U64_0_1.md)
defines the supported orders and the boundary of the evidence.

Keep two distinct paths. The specialized ABI receives a caller-owned aligned
cell in coherent RAM and permits concurrent tests. Structured memory uses
unique local references and bounded borrows, with sequential receipts.
Both paths share x86-64 instruction rules. The Rust source checker and
memory validator share a single order policy.

Use the scalar emitter's stack layout and arithmetic rules for acyclic
memory bodies. Different blocks have disjoint scalar slots. A reference
crosses an edge as a compile-time mapping to original storage. Require
every incoming path to agree on the mapping, including borrow status.
Reject repeated, dropped owned, freed and ambiguous references before
object publication. Avoid speculative execution of the other branch.
Checked operations require an explicit terminal trap environment.

The [example](../examples/m5_atomic_flow.ailig) and the [cross-runtime tests](../tests/test_composition_0_4.py)
exercise both paths, wraparound and all 25 CAS order pairs. Native tests
also exercise conflicting joins and arithmetic traps. Concurrent shared
references in structured code and hardware device effects remain open.

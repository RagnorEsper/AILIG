# ADR 0018: Explicit state/stack alternative for M1

Date: 2026-11-02. Status: accepted M1 control representation.

## Context

M1 explicitly permits a documented expressive alternative to recursive calls/native
stack semantics. Allowing recursive host interpretation before an ABI/stack lowering
contract would weaken admission. Acyclic source steps already compose into resumable
state machines with typed indexed recursive data.

## Decision

Use typed state transitions and explicit indexed frames as the supported M1
alternative. Preserve acyclic per-step CFG/direct/indirect call graphs. Represent
loop phases/counters and continuation/activation data explicitly in records/variants
and graph arenas. Budgets apply to each epoch; no finite total lifetime is required.

Deliver real source witnesses for nested loops and recursive-style push/unwind,
independent Python/Rust execution in four profiles, source roundtrip/maps and
negative checked capacity/overflow cases. Document representation and failure policy
in SOURCE_STATE_MACHINES_0_4. Do not claim automatic lowering of arbitrary recursive
source, native stack ABI, unlimited memory or universal termination.

## Consequences

The M1 control criterion can be assessed on executable source/CIR evidence instead
of a promise about future recursion. Native stack lowering/ABI remains M3/M4 work;
raw memory references remain M2. Existing bounded contracts stay fail-closed.

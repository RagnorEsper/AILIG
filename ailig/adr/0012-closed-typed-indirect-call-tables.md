# ADR 0012: Closed typed indirect-call tables

Date: 2026-11-02. Status: accepted for experimental pure structured execution.

## Context

M1 needs typed dynamic dispatch. Linked runtimes execute acyclic calls and hosted
memory adapters assume statically named callees. Native addresses and effects
lack their later memory/ABI contracts.

## Decision

Add `call.table` with a bounded immutable local target set and u32 selector.
Require identical pure signatures, include all targets in cycle analysis, derive
worst-case costs component-wise, and execute exactly one checked target. Preserve
canonical CIR and both independent implementations. Admit pure only and preserve
the shared freeze. Source and CIR expose no ambient lookup.

## Consequences

Provides executable indirect dispatch without native pointers or recursion.
Extending profiles must address memory/effects and every lowering adapter first.
Recursive data and general source control flow remain M1 obligations.

Profile-admission update: ADR 0017 extends computational epochs/tables to all four
value profiles with explicit effect/ABI and unsupported-memory gates. The original
pure-only restriction above records the earlier implementation stage.

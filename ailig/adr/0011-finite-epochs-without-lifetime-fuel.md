# ADR 0011 — finite epochs without mandatory lifetime fuel

Status: accepted experimental direction, 2026-11-02; no release promotion.

Preserve bounded acyclic core functions and existing conditional-loop plans.
Compose them through resumable, explicitly scheduled epochs instead of removing
their validation/resource limits or imposing a finite total service lifespan.

State checkpoints are fixed-shape, typed, program-bound and hash-linked. A caller
retains the expected checkpoint identity independently. Hashes are consistency
evidence, not authorization or attestation. No external effects or automatic
background scheduling are introduced. Cancellation is explicit and cooperative.

This does not replace full M1 source control flow or M2 memory/ownership semantics.
STRUCTURED_EPOCH_0_4.md defines the admitted slice and its remaining obligations.

Profile-admission update: ADR 0017 extends computational epochs/tables to all four
value profiles with explicit effect/ABI and unsupported-memory gates. The original
pure-only restriction above records the earlier implementation stage.

# ADR 0015: Explicit four-profile value source

Date: 2026-11-02. Status: accepted experimental frontend.

## Context

Shared value computations already execute in four CIR profiles, but the source
frontend admits pure only. Tests embedded descriptors manually, which is unsuitable
as the programming interface. Profile effects remain separately incomplete.

## Decision

Add an explicit 0.4 value-source projection with all four profile headers. Reuse
each implementation's independently implemented value parser, then rebuild every
typed identity and canonical artifact for the selected profile and validate it.
Retarget only typed metadata, leaving literal payloads opaque. Keep 0.3 pure-only
frontend stable and expose explicit 0.4 compile/run/format/map CLI commands. Bind
source maps to original source and final profile-specific CIR identities.

## Evidence and limits

Execute all 430 experimental integer operations in every profile with independent
Python/Rust outcome comparison; also compare full compilation, formatter/maps and
negative admission. Preserve narrower extension gates (notably pure-only dispatch).
No hardware, capabilities or unsupported type semantics are gained by a header.
This does not complete M1 recursive data/control-flow obligations or M2-M7 effects.

Profile-admission update: ADR 0017 extends computational epochs/tables to all four
value profiles with explicit effect/ABI and unsupported-memory gates. The original
pure-only restriction above records the earlier implementation stage.

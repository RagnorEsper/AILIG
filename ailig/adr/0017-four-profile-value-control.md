# ADR 0017: Coordinated four-profile value control

Date: 2026-11-02. Status: accepted experimental M1 control contract.

## Decision

Extend typed indirect tables to effect-free AILIG-ABI targets in all four profiles.
All target signatures must remain identical, table indices checked and all possible
edges included in cycle/depth/cost admission. Broader profile headers do not enable
foreign/native function pointers. Temporal memory bindings/schedules explicitly
reject tables until their dynamic lowering can account for selected execution paths.

Permit the epoch projection to consume the same `ailig 0.4` four-profile value
source as the ordinary value frontend. Preserve legacy `ailig 0.3` pure syntax.
Require EVERY declared function, even unused, to have empty effects and AILIG ABI
before starting/resuming an epoch. Existing body validation permits no ambient
I/O operation, and the epoch API supplies no memory overrides or external provider.

Retain all epoch fuel/bytes/work/checkpoint/anchor/cancellation policies. The source
map embeds the appropriate versioned body map (legacy structured or profile value),
with original line positions and separate source identities. Compile/format/map/run
remain independent Python/Rust implementations of the same value semantics.

## Evidence and limits

Corpus composes graph traversal, two selected table targets and resumed execution
in every profile. It compares canonical programs/outcomes/maps, cancellation,
foreign checkpoints, rejects effectful/foreign-ABI declarations and unsupported
memory adapters. This supersedes earlier pure-only profile admission in ADRs
0011-0013/0015; it does not add effects or native stack/ABI semantics.

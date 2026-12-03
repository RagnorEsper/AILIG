# AILIG Profile Architecture 0.2

Status: accepted architecture; the shared four-profile subset is frozen by `PROFILE_COMPATIBILITY_FREEZE_0_3.md`, while profile-specific extensions remain incomplete.

## Purpose

AILIG is one language spanning deterministic computation, hosted applications,
systems software, and freestanding code. Profiles restrict available semantics; they
do not create different languages. A module accepted by a narrower profile keeps the
same meaning when embedded in a broader profile.

The canonical typed representation is authoritative. AI-oriented structured
construction is the primary interface. AILIG-G is a lossless human projection of the
same program, not a competing source of semantics.

## Normative profiles

1. `pure`: deterministic computation without external effects or ambient authority.
2. `hosted`: OS-hosted applications with explicit I/O capabilities, structured
   concurrency, cancellation, budgets, and durable outcomes.
3. `systems`: explicit layout, bounded unsafe regions, FFI, atomics, volatile access,
   address spaces, MMIO, interrupts, and target ABI contracts.
4. `freestanding`: no OS, mandatory allocator, or rich runtime; explicit entry ABI,
   linker layout, startup state, panic policy, and target features.

The old `system`, `boot`, `core`, `device`, `agent`, `web`, and `compute` values in
module 0.1 remain bootstrap compatibility categories and gain no execution semantics.
Module 0.2 replaces them with the four normative profiles. Web, agent, device, and
compute become capability/library namespaces.

## Developer Preview compatibility freeze

The first supported subset across all four profiles is frozen normatively by
`PROFILE_COMPATIBILITY_FREEZE_0_3.md` and its machine-readable
`PROFILE_COMPATIBILITY_MATRIX_0_3.json`.

That freeze is intentionally narrower than the complete feature declarations in the
type and operation registries. Hosted effects, systems effects, raw/reference/slice
integration, floating point, char, and freestanding backend contracts remain separate
gates. A declaration that a feature belongs to a profile does not by itself promote
that feature into the frozen subset.

## Shared semantic core

All profiles share fixed-width values, bytes, arrays, records, tagged unions, explicit
results, canonical identities, checked arithmetic by default, deterministic evaluation
order, explicit effects/capabilities, structured diagnostics, and evidenced lowering.
Floating point requires an explicit reproducibility mode.

## Memory model direction

Safe values and references are the default. Systems/freestanding code may open
lexically bounded `unsafe` regions represented as typed CIR operations, never unchecked
text. Required concepts include explicit size/alignment/endianness/address space,
owned/shared/unique/raw references, regions, initialization state, atomic ordering,
volatile access, and allocation as a capability.

The initial compiler may conservatively reject valid programs. It must not accept
unproven safety outside an explicit unsafe region.

## AI-first and human projection

The AI form is typed, normalized, graph-addressable, patchable by stable identity, and
able to carry local contracts and evidence. AILIG-G must format deterministically,
round-trip without semantic loss, retain source maps, and expose no text-only feature.
AI-generated CIR and human-authored AILIG-G must converge to identical canonical bytes.

## Backend order

Planning order revised by
[ADR-0008](../adr/0008-initial-systems-target-and-backend-order.md) on 2026-11-01:

1. retain independent Python/Rust reference interpreters for `pure` and their
   conformance; existing hosted slices remain independent;
2. close the necessary executable language/memory subset and version the initial
   target/ABI/lowering contract;
3. generate real machine code and ELF64 objects for the initial working target
   `x86_64-unknown-none`, with independent output validation;
4. extend lowering to explicitly contracted systems/device operations;
5. deliver freestanding linking/startup and minimal boot/device language fixtures.

WebAssembly/Component/WASI and Linux application backends are optional portability
tracks, not prerequisites for systems/freestanding readiness. Bootstrap host binaries
are not compiled AILIG target programs. The target identifier does not define a
complete ABI: M3 must specify its details before implementation/promotion. This
planning revision creates no new admitted operation or release readiness claim.

LLVM, Cranelift, MLIR, Rust, C, and assembly may be bootstrap tools but do not own AILIG
semantics. A Developer Preview requires every P0 gate in
`AILIG_DEVELOPER_PREVIEW_GATES.md`.

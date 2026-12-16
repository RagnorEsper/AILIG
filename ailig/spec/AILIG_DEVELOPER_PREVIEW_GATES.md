# AILIG Developer Preview Gates

Status: active release checklist. No public stability claim is allowed until all P0
gates pass.

## P0 — semantic foundation

- [x] Freeze the supported shared semantic subset for the four normative profiles; profile-specific extensions remain gated independently.
- [ ] Publish normative type, evaluation, integer, error, and effect semantics.
- [ ] Define the memory model and unsafe boundary.
- [ ] Define canonical AI representation and lossless AILIG-G projection.
- [x] Version operation/type/profile registries independently of implementations.
  Evidence: `PROFILE_COMPATIBILITY_FREEZE_0_3.md` and `PROFILE_COMPATIBILITY_MATRIX_0_3.json`.
- [ ] Require Python/Rust differential validation for every normative artifact.

## P0 — usable language

- [ ] Functions, scopes, records, tagged unions, arrays, bytes, and strings.
- [x] Explicit `Result` propagation without mandatory unwinding.
- [x] Modules, imports, visibility, package manifest, and reproducible lockfile.
- [x] Deterministic formatter and structured test runner.
- [x] Hosted file, process, clock, and network APIs behind capabilities in [Flow 0.5](HOSTED_CAPABILITY_ABI_0_5.md) only.
- [ ] Builds do not require project-internal scripts to be invoked manually.

## P0 — toolchain and distribution

- [ ] One-command supported-Linux installation.
- [x] `ailig new`, `check`, `test`, `build`, and `fmt`.
- [ ] Versioned reproducible packages and checksums.
- [ ] One portable backend and one native Linux backend.
- [ ] Language reference, tutorial, API docs, examples, and migration notes.
- [ ] Third-party consumable conformance suite.

## P1 — systems readiness

- [ ] Layout, pointers/references, regions, initialization, and allocation.
- [ ] FFI/ABI, atomics, volatile, MMIO, linker sections, and target descriptions.
- [ ] Freestanding build with explicit startup and panic policies.
- [ ] Minimal AILIG-produced ELF boots in QEMU and emits verified serial output.
- [ ] Negative tests for aliasing, use-after-free, layout, and unsafe escape.

## P1 — AI-first development

- [ ] Stable node identities and local typed patches.
- [ ] Machine-readable intent, contracts, diagnostics, provenance, and evidence.
- [ ] Token-efficient normalized representation benchmarked against source text.
- [ ] Bidirectional AI form ↔ AILIG-G corpus.
- [ ] Model-independent bounded diagnostic repair loop.

Release labels: `bootstrap` (current), `developer-preview` (P0), `experimental` (P1
plus real programs), and `stable-1.0` (compatibility/security/ecosystem review).

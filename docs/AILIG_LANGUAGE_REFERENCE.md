# AILIG — referência consolidada de capacidades

Gerado por `python -m ailig.language_inventory_0_1 --write`. Não editar manualmente.

Este índice liga recurso, fonte, CIR, execução, perfis e testes. Arquivos de teste são
testemunhos de cobertura. O resultado de cada execução depende da revisão testada.
O backend nativo experimental emite ELF64 para Linux x86-64 no subconjunto documentado.
Nenhuma promoção decorre deste inventário.

Perfis indicam escopo declarado/revisado, não suporte integral; estado e limites
qualificam cada recurso. Uma lista de fonte vazia também pode significar API/plano externo.

Hashes de arquivos vinculam texto UTF-8 com CRLF normalizado para LF; não são
atestação dos bytes físicos nem assinatura. A matriz normativa mantém sua política própria.

Autoridades: [Charter](../ailig/spec/CHARTER.md), [freeze](../ailig/spec/PROFILE_COMPATIBILITY_FREEZE_0_3.md),
[roadmap](../AILIG_RESEARCH_AND_ROADMAP.md), [ADR do alvo](../ailig/adr/0008-initial-systems-target-and-backend-order.md).

Inventário: `8150c196e7f9ef1ee2ad957593ff6da4b72af37618ccaf2f3d6fab33aba919d7`. Matriz: `d4b5e50d42eaf1ad3f3138116ea2d3ba5ca35163158c7e52bbacf4ece1c2c24a`.

Cobertura: 37 grupos, 729 operações e 30 tipos/construtores declarados.

## Índice por recurso

| Recurso | Marco | Estado | Promoção | Fonte | Perfis declarados/escopo |
|---|---|---|---|---|---|
| [ai-typed-patches](#ai-typed-patches) | M8 | partial | experimental | pure | pure |
| [approved-create-provider](#approved-create-provider) | M7 | executable-subset | experimental | ausente/não aplicável | hosted |
| [bounded-loops](#bounded-loops) | M1 | executable-subset | experimental | ausente/não aplicável | hosted, systems, freestanding, pure |
| [conformance](#conformance) | M9 | partial | tooling | ausente/não aplicável | pure, hosted, systems, freestanding |
| [distribution](#distribution) | M9 | partial | tooling | ausente/não aplicável | pure, hosted, systems, freestanding |
| [flow-process](#flow-process) | M7 | partial | experimental | hosted | hosted |
| [flow-source](#flow-source) | M7 | partial | experimental | pure, hosted, systems, freestanding | pure, hosted, systems, freestanding |
| [freestanding](#freestanding) | M6 | partial | experimental | freestanding | freestanding |
| [hosted-abi](#hosted-abi) | M7 | executable-subset | normative-extension | hosted | hosted |
| [hosted-clock](#hosted-clock) | M7 | executable-subset | experimental | ausente/não aplicável | hosted |
| [hosted-create](#hosted-create) | M7 | executable-subset | experimental | ausente/não aplicável | hosted |
| [hosted-files](#hosted-files) | M7 | executable-subset | experimental | ausente/não aplicável | hosted |
| [indirect-call-tables](#indirect-call-tables) | M1 | executable-subset | experimental | pure, hosted, systems, freestanding | pure, hosted, systems, freestanding |
| [legacy-effect-protocol](#legacy-effect-protocol) | M7 | partial | experimental | ausente/não aplicável | pure, hosted, systems, freestanding |
| [long-lived-control-flow](#long-lived-control-flow) | M1 | executable-subset | experimental | pure, hosted, systems, freestanding | pure, hosted, systems, freestanding |
| [memory-codecs](#memory-codecs) | M2 | executable-subset | experimental | ausente/não aplicável | hosted, systems, freestanding |
| [memory-lifecycle](#memory-lifecycle) | M2 | partial | experimental | ausente/não aplicável | hosted, systems, freestanding |
| [memory-structured](#memory-structured) | M2 | partial | experimental | ausente/não aplicável | hosted, systems, freestanding |
| [named-types-dispatch](#named-types-dispatch) | M1 | executable-subset | experimental | pure, hosted, systems, freestanding | pure, hosted, systems, freestanding |
| [native-codegen](#native-codegen) | M4 | partial | experimental | freestanding | systems, freestanding |
| [network-abi](#network-abi) | M7 | partial | experimental | hosted | hosted |
| [process-bootstrap](#process-bootstrap) | M7 | partial | experimental | ausente/não aplicável | hosted |
| [profile-value-source](#profile-value-source) | M1 | executable-subset | experimental | pure, hosted, systems, freestanding | pure, hosted, systems, freestanding |
| [project-toolchain](#project-toolchain) | M1 | executable-subset | tooling | pure | pure |
| [recursive-indexed-graphs](#recursive-indexed-graphs) | M1 | executable-subset | experimental | pure, hosted, systems, freestanding | pure, hosted, systems, freestanding |
| [reference-documentation](#reference-documentation) | M0 | partial | tooling | ausente/não aplicável | pure, hosted, systems, freestanding |
| [reference-pointer-slice](#reference-pointer-slice) | M2 | executable-subset | normative-extension | pure, hosted, systems, freestanding | pure, hosted, systems, freestanding |
| [reproducible-soft-floats](#reproducible-soft-floats) | M1 | executable-subset | normative-extension | pure | pure, hosted, systems, freestanding |
| [shared-core](#shared-core) | M1 | executable-subset | shared-core | pure, hosted, systems, freestanding | pure, hosted, systems, freestanding |
| [systems-hardware](#systems-hardware) | M5 | partial | experimental | systems, freestanding | systems, freestanding |
| [systems-integer-operations](#systems-integer-operations) | M1 | executable-subset | experimental | pure, hosted, systems, freestanding | pure, hosted, systems, freestanding |
| [target-abi](#target-abi) | M3 | partial | experimental | ausente/não aplicável | systems, freestanding |
| [trust-release](#trust-release) | M9 | executable-subset | experimental | ausente/não aplicável | pure, hosted, systems, freestanding |
| [typed-source](#typed-source) | M1 | partial | tooling | pure | pure, hosted, systems, freestanding |
| [unicode-char](#unicode-char) | M1 | executable-subset | normative-extension | pure | pure, hosted, systems, freestanding |
| [unit-address](#unit-address) | M1 | executable-subset | normative-extension | pure, hosted, systems, freestanding | pure, hosted, systems, freestanding |
| [unsafe-descriptors](#unsafe-descriptors) | M2 | descriptor-only | experimental | ausente/não aplicável | systems, freestanding |

## ai-typed-patches

Typed graph snapshots, local patches and bounded repair

Limite: Snapshot/project/select and 1..64 scoped operation replacements execute independently; repair tries <=8 supplied candidates. Does not edit CFG/signatures, rename/move nodes or provide durable multiwriter CAS. Benchmark bytes are not model tokens/quality. Python coordinates in-memory terminator edits across independent modules. Rust verifies resulting snapshots in tests.

Próximo: Extend typed graph edits with explicit identity policy, behavioral checks, transactional multi-module changes and reproducible model/tokenizer evaluation.

Backend nativo AILIG: `absent`.

- source: [ailig/ai_typed_patch_0_4.py](../ailig/ai_typed_patch_0_4.py)
- cir: [ailig/ai_typed_patch_0_4.py](../ailig/ai_typed_patch_0_4.py)
- python: [ailig/ai_typed_patch_0_4.py](../ailig/ai_typed_patch_0_4.py), [ailig/ai_patch_benchmark_0_4.py](../ailig/ai_patch_benchmark_0_4.py), [ailig/graph_transaction_0_5.py](../ailig/graph_transaction_0_5.py)
- rust: [ailig/validator-rs/src/ai_typed_patch_0_4.rs](../ailig/validator-rs/src/ai_typed_patch_0_4.rs)
- tests: [ailig/tests/test_ai_typed_patch_0_4.py](../ailig/tests/test_ai_typed_patch_0_4.py), [ailig/tests/test_review_contracts_0_4.py](../ailig/tests/test_review_contracts_0_4.py), [ailig/tests/test_graph_transaction_0_5.py](../ailig/tests/test_graph_transaction_0_5.py)
- contracts: [ailig/spec/AI_TYPED_PATCH_0_4.md](../ailig/spec/AI_TYPED_PATCH_0_4.md), [ailig/adr/0047-local-edit-structure.md](../ailig/adr/0047-local-edit-structure.md), [docs/AILIG_M8_CFG.md](../docs/AILIG_M8_CFG.md)

## approved-create-provider

Persistent execution-only approved-create provider

Limite: One preapproved frozen intent, bounded requests and cached outcomes. Guest cannot grant approval/change program or paths. Model/UI tool registration is separate; no automatic reapproval/restart.

Próximo: Maintain authority separation; verify lifecycle and publication evidence. Application/model integration remains outside language delivery.

Backend nativo AILIG: `absent`.

- source: ausente/não aplicável (ver limite)
- cir: [ailig/hosted_create_provider_0_4.py](../ailig/hosted_create_provider_0_4.py)
- python: [ailig/hosted_create_provider_0_4.py](../ailig/hosted_create_provider_0_4.py)
- rust: [ailig/validator-rs/src/hosted_create_provider_0_4.rs](../ailig/validator-rs/src/hosted_create_provider_0_4.rs)
- tests: [ailig/tests/test_hosted_create_provider_0_4.py](../ailig/tests/test_hosted_create_provider_0_4.py)
- contracts: [ailig/spec/HOSTED_FILE_CREATE_ABI_0_4.md](../ailig/spec/HOSTED_FILE_CREATE_ABI_0_4.md)

## bounded-loops

Fuel-bounded counted, conditional and memory loop plans

Limite: External versioned plans compose acyclic step/predicate bodies with fuel <=65536. Legacy raw plans have no direct counted-plan syntax; the coordinated G_EPOCH projection exposes predicate/step loops and explicit state-machine alternatives in source. Memory variants prohibit pure temporal memory.

Próximo: Integrate explicit loop state/control semantics into source/CIR as a versioned extension while preserving bounded contracts and failure outcomes.

Backend nativo AILIG: `absent`.

- source: ausente/não aplicável (ver limite)
- cir: [ailig/structured_counted_loop_0_4.py](../ailig/structured_counted_loop_0_4.py), [ailig/structured_conditional_loop_0_4.py](../ailig/structured_conditional_loop_0_4.py), [ailig/structured_memory_conditional_loop_0_4.py](../ailig/structured_memory_conditional_loop_0_4.py)
- python: [ailig/structured_counted_loop_0_4.py](../ailig/structured_counted_loop_0_4.py), [ailig/structured_conditional_loop_0_4.py](../ailig/structured_conditional_loop_0_4.py), [ailig/structured_memory_conditional_loop_0_4.py](../ailig/structured_memory_conditional_loop_0_4.py)
- rust: [ailig/validator-rs/src/structured_counted_loop_0_4.rs](../ailig/validator-rs/src/structured_counted_loop_0_4.rs), [ailig/validator-rs/src/structured_conditional_loop_0_4.rs](../ailig/validator-rs/src/structured_conditional_loop_0_4.rs), [ailig/validator-rs/src/structured_memory_conditional_loop_0_4.rs](../ailig/validator-rs/src/structured_memory_conditional_loop_0_4.rs)
- tests: [ailig/tests/test_structured_counted_loop_0_4.py](../ailig/tests/test_structured_counted_loop_0_4.py), [ailig/tests/test_structured_conditional_loop_0_4.py](../ailig/tests/test_structured_conditional_loop_0_4.py), [ailig/tests/test_structured_memory_conditional_loop_0_4.py](../ailig/tests/test_structured_memory_conditional_loop_0_4.py)
- contracts: [ailig/spec/STRUCTURED_COUNTED_LOOP_0_4.md](../ailig/spec/STRUCTURED_COUNTED_LOOP_0_4.md), [ailig/spec/STRUCTURED_CONDITIONAL_LOOP_0_4.md](../ailig/spec/STRUCTURED_CONDITIONAL_LOOP_0_4.md), [ailig/spec/STRUCTURED_MEMORY_CONDITIONAL_LOOP_0_4.md](../ailig/spec/STRUCTURED_MEMORY_CONDITIONAL_LOOP_0_4.md)

## conformance

Differential campaigns, fuzz and external conformance

Limite: Existing exact-head differential/fuzz/roundtrip checks and distributable numerical campaign are substantial evidence, not complete third-party conformance for all language/system targets or correctness proof.

Próximo: Export full versioned conformance with target/backend tests and adversarial corpora; require exact-head evidence for promotion and separate it from inventory completion.

Backend nativo AILIG: `not-applicable`.

- source: ausente/não aplicável (ver limite)
- cir: ausente/não aplicável (ver limite)
- python: [ailig/pure_freeze_conformance_0_3.py](../ailig/pure_freeze_conformance_0_3.py), [ailig/float_native_differential_0_4.py](../ailig/float_native_differential_0_4.py), [ailig/structural_fuzz_gate.py](../ailig/structural_fuzz_gate.py), [ailig/conformance_shard.py](../ailig/conformance_shard.py)
- rust: ausente/não aplicável (ver limite)
- tests: [ailig/tests/test_pure_freeze_conformance_0_3.py](../ailig/tests/test_pure_freeze_conformance_0_3.py), [ailig/tests/test_normative_matrix_0_1.py](../ailig/tests/test_normative_matrix_0_1.py), [ailig/tests/test_float_native_differential_0_4.py](../ailig/tests/test_float_native_differential_0_4.py)
- contracts: [ailig/spec/DIFFERENTIAL_TESTING.md](../ailig/spec/DIFFERENTIAL_TESTING.md), [ailig/spec/COVERAGE_GUIDED_FUZZING.md](../ailig/spec/COVERAGE_GUIDED_FUZZING.md), [ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md](../ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md), [.github/workflows/ailig-conformance.yml](../.github/workflows/ailig-conformance.yml)

## distribution

Experimental toolchain bundles and installed smoke

Limite: Linux/Windows toolchain packages, checksums and isolated install/smoke exist. Bundled host executables are not native AILIG backends; public stable signed release remains open.

Próximo: Publish supported target/host/version matrix, complete package verification and recovery policy, external conformance and compatibility/security review.

Backend nativo AILIG: `not-applicable`.

- source: ausente/não aplicável (ver limite)
- cir: ausente/não aplicável (ver limite)
- python: [ailig/toolchain_bundle_0_4.py](../ailig/toolchain_bundle_0_4.py)
- rust: ausente/não aplicável (ver limite)
- tests: [ailig/tests/test_toolchain_bundle_0_4.py](../ailig/tests/test_toolchain_bundle_0_4.py)
- contracts: [ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md](../ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md), [.github/workflows/ailig-toolchain-packages.yml](../.github/workflows/ailig-toolchain-packages.yml)

## flow-process

Hosted single-use child process

Limite: Python and Rust dispatch and replay. Fixed trusted host command, direct child ownership, exit code only. No descendant containment.

Próximo: Retain cross-platform recovery tests and evaluate deployment-specific guarantees separately.

Backend nativo AILIG: `absent`.

- source: [ailig/examples/m7_resources.flow](../ailig/examples/m7_resources.flow)
- cir: [ailig/hosted_flow_0_4.py](../ailig/hosted_flow_0_4.py)
- python: [ailig/hosted_resources_0_5.py](../ailig/hosted_resources_0_5.py), [ailig/g_flow_0_5.py](../ailig/g_flow_0_5.py), [ailig/flow_verified_0_5.py](../ailig/flow_verified_0_5.py)
- rust: [ailig/validator-rs/src/flow_0_5.rs](../ailig/validator-rs/src/flow_0_5.rs), [ailig/validator-rs/src/flow_host_0_5.rs](../ailig/validator-rs/src/flow_host_0_5.rs), [ailig/validator-rs/src/flow_host_0_5/trust.rs](../ailig/validator-rs/src/flow_host_0_5/trust.rs)
- tests: [ailig/tests/test_hosted_resources_0_5.py](../ailig/tests/test_hosted_resources_0_5.py), [ailig/tests/test_flow_rust_0_5.py](../ailig/tests/test_flow_rust_0_5.py), [ailig/validator-rs/tests/flow_host_0_5.rs](../ailig/validator-rs/tests/flow_host_0_5.rs)
- contracts: [ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md](../ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md), [ailig/spec/AILIG_PROFILE_ARCHITECTURE_0_2.md](../ailig/spec/AILIG_PROFILE_ARCHITECTURE_0_2.md), [ailig/spec/AILIG_M7_RESOURCES_0_5.md](../ailig/spec/AILIG_M7_RESOURCES_0_5.md), [ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md](../ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md), [ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md](../ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md), [ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md](../ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md)

## flow-source

Flow source and bounded base library

Limite: Flow source in Python and Rust. Bounded u64 collection, one private byte arena outside pure, externally bound hosted imports only.

Próximo: Retain cross-platform recovery tests and evaluate deployment-specific guarantees separately.

Backend nativo AILIG: `absent`.

- source: [ailig/examples/m7_base.flow](../ailig/examples/m7_base.flow), [ailig/examples/m7_hosted.flow](../ailig/examples/m7_hosted.flow)
- cir: [ailig/hosted_flow_0_4.py](../ailig/hosted_flow_0_4.py)
- python: [ailig/g_flow_0_5.py](../ailig/g_flow_0_5.py), [ailig/flow_base_0_5.py](../ailig/flow_base_0_5.py), [ailig/flow_verified_0_5.py](../ailig/flow_verified_0_5.py)
- rust: [ailig/validator-rs/src/flow_0_5.rs](../ailig/validator-rs/src/flow_0_5.rs), [ailig/validator-rs/src/flow_host_0_5.rs](../ailig/validator-rs/src/flow_host_0_5.rs), [ailig/validator-rs/src/flow_host_0_5/trust.rs](../ailig/validator-rs/src/flow_host_0_5/trust.rs)
- tests: [ailig/tests/test_g_flow_0_5.py](../ailig/tests/test_g_flow_0_5.py), [ailig/tests/test_hosted_flow_0_4.py](../ailig/tests/test_hosted_flow_0_4.py), [ailig/tests/test_flow_rust_0_5.py](../ailig/tests/test_flow_rust_0_5.py), [ailig/validator-rs/tests/flow_host_0_5.rs](../ailig/validator-rs/tests/flow_host_0_5.rs)
- contracts: [ailig/spec/AILIG_M7_FLOW_SOURCE_0_5.md](../ailig/spec/AILIG_M7_FLOW_SOURCE_0_5.md), [ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md](../ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md), [ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md](../ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md), [ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md](../ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md)

## freestanding

OS-independent build, link and startup

Limite: Static x86-64 image. External Linux laboratory loader, simulated mailbox and INT3. No firmware boot, TLS or physical devices.

Próximo: Extend the loader contract to a second test environment and generalize image inputs.

Backend nativo AILIG: `experimental`.

- source: [ailig/examples/m5_atomic_flow.ailig](../ailig/examples/m5_atomic_flow.ailig)
- cir: [ailig/memory_cir_0_4.py](../ailig/memory_cir_0_4.py)
- python: [ailig/freestanding_0_1.py](../ailig/freestanding_0_1.py), [ailig/platform_memory_0_4.py](../ailig/platform_memory_0_4.py), [ailig/toolchain_bundle_0_4.py](../ailig/toolchain_bundle_0_4.py)
- rust: ausente/não aplicável (ver limite)
- tests: [docs/fixtures/test_ailig_m4_scalar.py](../docs/fixtures/test_ailig_m4_scalar.py)
- contracts: [ailig/spec/AILIG_PROFILE_ARCHITECTURE_0_2.md](../ailig/spec/AILIG_PROFILE_ARCHITECTURE_0_2.md), [ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md](../ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md), [ailig/spec/CHARTER.md](../ailig/spec/CHARTER.md), [ailig/spec/AILIG_M6_IMAGE_0_1.md](../ailig/spec/AILIG_M6_IMAGE_0_1.md)

## hosted-abi

Flow 0.5 hosted capability contract

Limite: Flow interpreter only. Signed admission and audit require an embedded Rust host, private storage and trusted loopback.

Próximo: Preserve the canonical vectors across compatible runtime changes.

Backend nativo AILIG: `absent`.

- source: [ailig/examples/m7_hosted.flow](../ailig/examples/m7_hosted.flow), [ailig/examples/m7_resources.flow](../ailig/examples/m7_resources.flow)
- cir: [ailig/hosted_flow_0_4.py](../ailig/hosted_flow_0_4.py)
- python: [ailig/hosted_resources_0_5.py](../ailig/hosted_resources_0_5.py), [ailig/g_flow_0_5.py](../ailig/g_flow_0_5.py), [ailig/flow_verified_0_5.py](../ailig/flow_verified_0_5.py)
- rust: [ailig/validator-rs/src/flow_0_5.rs](../ailig/validator-rs/src/flow_0_5.rs), [ailig/validator-rs/src/flow_host_0_5.rs](../ailig/validator-rs/src/flow_host_0_5.rs), [ailig/validator-rs/src/flow_host_0_5/trust.rs](../ailig/validator-rs/src/flow_host_0_5/trust.rs)
- tests: [ailig/tests/test_hosted_resources_0_5.py](../ailig/tests/test_hosted_resources_0_5.py), [ailig/tests/test_flow_rust_0_5.py](../ailig/tests/test_flow_rust_0_5.py), [ailig/validator-rs/tests/flow_host_0_5.rs](../ailig/validator-rs/tests/flow_host_0_5.rs), [ailig/tests/test_hosted_flow_0_4.py](../ailig/tests/test_hosted_flow_0_4.py), [ailig/tests/test_normative_matrix_0_1.py](../ailig/tests/test_normative_matrix_0_1.py), [ailig/tests/test_review_contracts_0_4.py](../ailig/tests/test_review_contracts_0_4.py)
- contracts: [ailig/spec/HOSTED_CAPABILITY_ABI_0_5.md](../ailig/spec/HOSTED_CAPABILITY_ABI_0_5.md), [ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md](../ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md), [ailig/spec/AILIG_PROFILE_ARCHITECTURE_0_2.md](../ailig/spec/AILIG_PROFILE_ARCHITECTURE_0_2.md), [ailig/spec/AILIG_M7_RESOURCES_0_5.md](../ailig/spec/AILIG_M7_RESOURCES_0_5.md), [ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md](../ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md), [ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md](../ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md), [ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md](../ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md)

## hosted-clock

Capability-bound clock capture and replay

Limite: Typed entry capture under host authority, lease and budgets. Replay is consistency evidence, not clock attestation. No general interleaved clock effect or complete source API. Python and Rust compose bounded calls, loops and branches between kernels with persistent per-import accounting.

Próximo: Retain cross-platform recovery tests and evaluate deployment-specific guarantees separately.

Backend nativo AILIG: `absent`.

- source: ausente/não aplicável (ver limite)
- cir: [ailig/hosted_clock_0_4.py](../ailig/hosted_clock_0_4.py)
- python: [ailig/hosted_clock_0_4.py](../ailig/hosted_clock_0_4.py), [ailig/hosted_flow_0_4.py](../ailig/hosted_flow_0_4.py), [ailig/flow_verified_0_5.py](../ailig/flow_verified_0_5.py)
- rust: [ailig/validator-rs/src/hosted_clock_0_4.rs](../ailig/validator-rs/src/hosted_clock_0_4.rs), [ailig/validator-rs/src/flow_0_5.rs](../ailig/validator-rs/src/flow_0_5.rs), [ailig/validator-rs/src/flow_host_0_5.rs](../ailig/validator-rs/src/flow_host_0_5.rs), [ailig/validator-rs/src/flow_host_0_5/trust.rs](../ailig/validator-rs/src/flow_host_0_5/trust.rs)
- tests: [ailig/tests/test_hosted_clock_0_4.py](../ailig/tests/test_hosted_clock_0_4.py), [ailig/tests/test_hosted_flow_0_4.py](../ailig/tests/test_hosted_flow_0_4.py), [ailig/tests/test_flow_rust_0_5.py](../ailig/tests/test_flow_rust_0_5.py), [ailig/validator-rs/tests/flow_host_0_5.rs](../ailig/validator-rs/tests/flow_host_0_5.rs)
- contracts: [ailig/spec/HOSTED_CLOCK_ABI_0_4.md](../ailig/spec/HOSTED_CLOCK_ABI_0_4.md), [ailig/spec/AILIG_M7_HOSTED_FLOW_0_4.md](../ailig/spec/AILIG_M7_HOSTED_FLOW_0_4.md), [ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md](../ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md), [ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md](../ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md), [ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md](../ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md)

## hosted-create

Operator-approved create-new publication

Limite: Exact-intent explicit operator approval, create-new only, durable consumption and conservative uncertainty. No overwrite/delete API, consent inference or universal power-loss guarantees. Python and Rust compose bounded calls, loops and branches between kernels with persistent per-import accounting.

Próximo: Retain cross-platform recovery tests and evaluate deployment-specific guarantees separately.

Backend nativo AILIG: `absent`.

- source: ausente/não aplicável (ver limite)
- cir: [ailig/hosted_create_0_4.py](../ailig/hosted_create_0_4.py)
- python: [ailig/hosted_create_0_4.py](../ailig/hosted_create_0_4.py), [ailig/hosted_flow_0_4.py](../ailig/hosted_flow_0_4.py), [ailig/flow_verified_0_5.py](../ailig/flow_verified_0_5.py)
- rust: [ailig/validator-rs/src/hosted_create_0_4.rs](../ailig/validator-rs/src/hosted_create_0_4.rs), [ailig/validator-rs/src/hosted_create_store_0_4.rs](../ailig/validator-rs/src/hosted_create_store_0_4.rs), [ailig/validator-rs/src/flow_0_5.rs](../ailig/validator-rs/src/flow_0_5.rs), [ailig/validator-rs/src/flow_host_0_5.rs](../ailig/validator-rs/src/flow_host_0_5.rs), [ailig/validator-rs/src/flow_host_0_5/trust.rs](../ailig/validator-rs/src/flow_host_0_5/trust.rs)
- tests: [ailig/tests/test_hosted_create_0_4.py](../ailig/tests/test_hosted_create_0_4.py), [ailig/tests/test_hosted_flow_0_4.py](../ailig/tests/test_hosted_flow_0_4.py), [ailig/tests/test_flow_rust_0_5.py](../ailig/tests/test_flow_rust_0_5.py), [ailig/validator-rs/tests/flow_host_0_5.rs](../ailig/validator-rs/tests/flow_host_0_5.rs)
- contracts: [ailig/spec/HOSTED_FILE_CREATE_ABI_0_4.md](../ailig/spec/HOSTED_FILE_CREATE_ABI_0_4.md), [ailig/spec/AILIG_M7_HOSTED_FLOW_0_4.md](../ailig/spec/AILIG_M7_HOSTED_FLOW_0_4.md), [ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md](../ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md), [ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md](../ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md), [ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md](../ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md)

## hosted-files

Handle-anchored bounded file reads

Limite: Rust provider owns capability directory handles and captures bounded regular files at entry. No atomic multi-file snapshot, general source syntax, arbitrary in-branch reads or complete filesystem API. Python and Rust compose bounded calls, loops and branches between kernels with persistent per-import accounting.

Próximo: Retain cross-platform recovery tests and evaluate deployment-specific guarantees separately.

Backend nativo AILIG: `absent`.

- source: ausente/não aplicável (ver limite)
- cir: [ailig/hosted_file_0_4.py](../ailig/hosted_file_0_4.py)
- python: [ailig/hosted_file_0_4.py](../ailig/hosted_file_0_4.py), [ailig/hosted_flow_0_4.py](../ailig/hosted_flow_0_4.py), [ailig/flow_verified_0_5.py](../ailig/flow_verified_0_5.py)
- rust: [ailig/validator-rs/src/hosted_file_0_4.rs](../ailig/validator-rs/src/hosted_file_0_4.rs), [ailig/validator-rs/src/flow_0_5.rs](../ailig/validator-rs/src/flow_0_5.rs), [ailig/validator-rs/src/flow_host_0_5.rs](../ailig/validator-rs/src/flow_host_0_5.rs), [ailig/validator-rs/src/flow_host_0_5/trust.rs](../ailig/validator-rs/src/flow_host_0_5/trust.rs)
- tests: [ailig/tests/test_hosted_file_0_4.py](../ailig/tests/test_hosted_file_0_4.py), [ailig/tests/test_hosted_flow_0_4.py](../ailig/tests/test_hosted_flow_0_4.py), [ailig/tests/test_flow_rust_0_5.py](../ailig/tests/test_flow_rust_0_5.py), [ailig/validator-rs/tests/flow_host_0_5.rs](../ailig/validator-rs/tests/flow_host_0_5.rs)
- contracts: [ailig/spec/HOSTED_FILE_READ_ABI_0_4.md](../ailig/spec/HOSTED_FILE_READ_ABI_0_4.md), [ailig/spec/AILIG_M7_HOSTED_FLOW_0_4.md](../ailig/spec/AILIG_M7_HOSTED_FLOW_0_4.md), [ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md](../ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md), [ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md](../ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md), [ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md](../ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md)

## indirect-call-tables

Closed typed indirect call tables

Limite: Four-profile structured linked value execution; sorted immutable table of 1..64 local targets with identical effect-free AILIG signatures, u32 selector, acyclic union of possible edges and depth<=64. No native addresses, transferable functions, recursive call edges or temporal-memory adapter lowering.

Próximo: Preserve profile/effect/ABI gates; dynamic memory/effect lowering requires separate contracts.

Backend nativo AILIG: `absent`.

- source: [ailig/g_structured_parser_0_3.py](../ailig/g_structured_parser_0_3.py), [ailig/examples/indirect_call.ailig](../ailig/examples/indirect_call.ailig)
- cir: [ailig/structured_control_flow_0_3.py](../ailig/structured_control_flow_0_3.py), [ailig/schemas/structured-function-body-0.3.schema.json](../ailig/schemas/structured-function-body-0.3.schema.json)
- python: [ailig/indirect_call_0_4.py](../ailig/indirect_call_0_4.py), [ailig/structured_linked_executor_0_3.py](../ailig/structured_linked_executor_0_3.py), [ailig/structured_linked_execution_requirements_0_3.py](../ailig/structured_linked_execution_requirements_0_3.py)
- rust: [ailig/validator-rs/src/indirect_call_0_4.rs](../ailig/validator-rs/src/indirect_call_0_4.rs), [ailig/validator-rs/src/structured_linked_0_3.rs](../ailig/validator-rs/src/structured_linked_0_3.rs)
- tests: [ailig/tests/test_indirect_call_0_4.py](../ailig/tests/test_indirect_call_0_4.py), [ailig/tests/test_profile_control_0_4.py](../ailig/tests/test_profile_control_0_4.py)
- contracts: [ailig/spec/INDIRECT_CALL_0_4.md](../ailig/spec/INDIRECT_CALL_0_4.md), [ailig/adr/0012-closed-typed-indirect-call-tables.md](../ailig/adr/0012-closed-typed-indirect-call-tables.md), [ailig/adr/0017-four-profile-value-control.md](../ailig/adr/0017-four-profile-value-control.md)

## legacy-effect-protocol

Bootstrap effects, authority and evidence protocol

Limite: Bootstrap contracts and simulated/read effects are not a complete typed hosted ABI or native CDBOS service implementation. Old profile categories do not add normative execution semantics.

Próximo: Map reusable authority/evidence guarantees into versioned typed profile APIs without treating bootstrap labels as executable support.

Backend nativo AILIG: `absent`.

- source: ausente/não aplicável (ver limite)
- cir: [ailig/cir_0_1.py](../ailig/cir_0_1.py), [ailig/effect_context.py](../ailig/effect_context.py)
- python: [ailig/authorization.py](../ailig/authorization.py), [ailig/effect_context.py](../ailig/effect_context.py), [ailig/effect_session.py](../ailig/effect_session.py), [ailig/simulated_effect.py](../ailig/simulated_effect.py), [ailig/read_effect.py](../ailig/read_effect.py)
- rust: [ailig/validator-rs/src/authorization.rs](../ailig/validator-rs/src/authorization.rs), [ailig/validator-rs/src/effect_context.rs](../ailig/validator-rs/src/effect_context.rs), [ailig/validator-rs/src/effect_session.rs](../ailig/validator-rs/src/effect_session.rs), [ailig/validator-rs/src/simulated_effect.rs](../ailig/validator-rs/src/simulated_effect.rs), [ailig/validator-rs/src/read_effect.rs](../ailig/validator-rs/src/read_effect.rs)
- tests: [ailig/tests/test_effect_context.py](../ailig/tests/test_effect_context.py), [ailig/tests/test_effect_session.py](../ailig/tests/test_effect_session.py), [ailig/tests/test_simulated_effect.py](../ailig/tests/test_simulated_effect.py), [ailig/tests/test_read_effect.py](../ailig/tests/test_read_effect.py)
- contracts: [ailig/spec/EFFECT_CONTEXT_0_1.md](../ailig/spec/EFFECT_CONTEXT_0_1.md), [ailig/spec/SIMULATED_EFFECT_0_1.md](../ailig/spec/SIMULATED_EFFECT_0_1.md), [ailig/spec/READ_EFFECT_0_1.md](../ailig/spec/READ_EFFECT_0_1.md)

## long-lived-control-flow

Persistent loops, recursion and indirect dispatch

Limite: Four-profile effect-free AILIG source epochs and explicit state/activation-stack control execute independently, including nested loops, push/unwind, yield/cancel and whole-epoch checked failure. No total lifetime fuel. All declarations must have empty effects/AILIG ABI. Graph frames are bounded, ordinary call DAG depth<=64, epoch depth<=16. No automatic recursive-source lowering, native cyclic CFG/stack ABI, OS preemption, external effects or systems backend. CFG validation/cost derivation use iterative dependency order and checked u64 metrics; large declared array arity cannot allocate unchecked port names.

Próximo: Require exact-head M1 gates and preserve bounded contracts; native stack/ABI/memory lowering belongs to M2-M4.

Backend nativo AILIG: `absent`.

- source: [ailig/g_epoch_0_4.py](../ailig/g_epoch_0_4.py), [ailig/examples/epoch_counter.ailig](../ailig/examples/epoch_counter.ailig), [ailig/examples/explicit_stack_factorial.ailig](../ailig/examples/explicit_stack_factorial.ailig), [ailig/examples/nested_loop_machine.ailig](../ailig/examples/nested_loop_machine.ailig)
- cir: [ailig/structured_conditional_loop_0_4.py](../ailig/structured_conditional_loop_0_4.py)
- python: [ailig/structured_epoch_0_4.py](../ailig/structured_epoch_0_4.py), [ailig/g_epoch_0_4.py](../ailig/g_epoch_0_4.py), [ailig/call_graph_0_4.py](../ailig/call_graph_0_4.py), [ailig/structured_linked_execution_requirements_0_3.py](../ailig/structured_linked_execution_requirements_0_3.py)
- rust: [ailig/validator-rs/src/structured_epoch_0_4.rs](../ailig/validator-rs/src/structured_epoch_0_4.rs), [ailig/validator-rs/src/g_epoch_0_4.rs](../ailig/validator-rs/src/g_epoch_0_4.rs), [ailig/validator-rs/src/graph_order_0_4.rs](../ailig/validator-rs/src/graph_order_0_4.rs)
- tests: [ailig/tests/test_structured_epoch_0_4.py](../ailig/tests/test_structured_epoch_0_4.py), [ailig/tests/test_g_epoch_0_4.py](../ailig/tests/test_g_epoch_0_4.py), [ailig/tests/test_call_graph_0_4.py](../ailig/tests/test_call_graph_0_4.py), [ailig/tests/test_profile_control_0_4.py](../ailig/tests/test_profile_control_0_4.py), [ailig/tests/test_state_machine_0_4.py](../ailig/tests/test_state_machine_0_4.py), [ailig/tests/test_control_analysis_0_4.py](../ailig/tests/test_control_analysis_0_4.py)
- contracts: [ailig/spec/STRUCTURED_EPOCH_0_4.md](../ailig/spec/STRUCTURED_EPOCH_0_4.md), [ailig/adr/0011-finite-epochs-without-lifetime-fuel.md](../ailig/adr/0011-finite-epochs-without-lifetime-fuel.md), [ailig/spec/G_EPOCH_0_4.md](../ailig/spec/G_EPOCH_0_4.md), [ailig/adr/0013-source-projection-for-resumable-epochs.md](../ailig/adr/0013-source-projection-for-resumable-epochs.md), [ailig/adr/0014-reference-call-stack-admission.md](../ailig/adr/0014-reference-call-stack-admission.md), [ailig/spec/SOURCE_STATE_MACHINES_0_4.md](../ailig/spec/SOURCE_STATE_MACHINES_0_4.md), [ailig/adr/0017-four-profile-value-control.md](../ailig/adr/0017-four-profile-value-control.md), [ailig/adr/0018-explicit-state-stack-control-alternative.md](../ailig/adr/0018-explicit-state-stack-control-alternative.md), [ailig/adr/0019-iterative-control-cost-analysis.md](../ailig/adr/0019-iterative-control-cost-analysis.md), [ailig/adr/0020-budget-preserving-source-formatting.md](../ailig/adr/0020-budget-preserving-source-formatting.md)

## memory-codecs

Target-endian primitive and aggregate modeled codecs

Limite: Modeled bool/char/integers/floats and existing arrays/semantic records have explicit target-endian codecs/padding. No host pointer dereference or platform C ABI equivalence.

Próximo: Expand admitted layout/value combinations with roundtrip/negative vectors and bind eventual real target lowering to identical semantics.

Backend nativo AILIG: `absent`.

- source: ausente/não aplicável (ver limite)
- cir: [ailig/memory_value_program_0_3.py](../ailig/memory_value_program_0_3.py)
- python: [ailig/memory_value_program_0_3.py](../ailig/memory_value_program_0_3.py)
- rust: [ailig/validator-rs/src/memory_value_program_0_3.rs](../ailig/validator-rs/src/memory_value_program_0_3.rs)
- tests: [ailig/tests/test_memory_primitives_0_4.py](../ailig/tests/test_memory_primitives_0_4.py), [ailig/tests/test_memory_value_program_0_3.py](../ailig/tests/test_memory_value_program_0_3.py)
- contracts: [ailig/spec/MEMORY_PRIMITIVE_CODECS_0_4.md](../ailig/spec/MEMORY_PRIMITIVE_CODECS_0_4.md)

## memory-lifecycle

Modeled regions, initialization and loan lifecycle

Limite: Executable lifetime/initialization/loan checks operate on modeled memory and capability-backed allocation. No physical target access or complete source integration.

Próximo: Complete path-sensitive ownership/provenance, escape and failure behavior before lowering memory to real targets.

Backend nativo AILIG: `absent`.

- source: ausente/não aplicável (ver limite)
- cir: [ailig/memory_model_0_3.py](../ailig/memory_model_0_3.py), [ailig/memory_program_0_3.py](../ailig/memory_program_0_3.py)
- python: [ailig/memory_model_0_3.py](../ailig/memory_model_0_3.py), [ailig/memory_program_0_3.py](../ailig/memory_program_0_3.py), [ailig/memory_stateful_program_0_4.py](../ailig/memory_stateful_program_0_4.py)
- rust: [ailig/validator-rs/src/memory_model_0_3.rs](../ailig/validator-rs/src/memory_model_0_3.rs), [ailig/validator-rs/src/memory_program_0_3.rs](../ailig/validator-rs/src/memory_program_0_3.rs), [ailig/validator-rs/src/memory_stateful_program_0_4.rs](../ailig/validator-rs/src/memory_stateful_program_0_4.rs)
- tests: [ailig/tests/test_memory_model_0_3.py](../ailig/tests/test_memory_model_0_3.py), [ailig/tests/test_memory_program_0_3.py](../ailig/tests/test_memory_program_0_3.py), [ailig/tests/test_memory_stateful_program_0_4.py](../ailig/tests/test_memory_stateful_program_0_4.py)
- contracts: [ailig/spec/MEMORY_MODEL_0_3.md](../ailig/spec/MEMORY_MODEL_0_3.md), [ailig/spec/MEMORY_STATEFUL_PROGRAM_0_4.md](../ailig/spec/MEMORY_STATEFUL_PROGRAM_0_4.md)

## memory-structured

Structured SSA, joins and temporal memory plans

Limite: Versioned modeled plans bridge temporal operations and structured SSA with bounded schedules/invariants. Not arbitrary general language memory operations or physical device memory.

Próximo: Complete path-sensitive typed memory/call integration, escape and provenance checks; preserve schedule identities before native lowering.

Backend nativo AILIG: `absent`.

- source: ausente/não aplicável (ver limite)
- cir: [ailig/structured_memory_ssa_0_4.py](../ailig/structured_memory_ssa_0_4.py), [ailig/structured_memory_join_0_4.py](../ailig/structured_memory_join_0_4.py), [ailig/structured_memory_unified_0_4.py](../ailig/structured_memory_unified_0_4.py)
- python: [ailig/structured_memory_ssa_0_4.py](../ailig/structured_memory_ssa_0_4.py), [ailig/structured_memory_join_0_4.py](../ailig/structured_memory_join_0_4.py), [ailig/structured_memory_unified_0_4.py](../ailig/structured_memory_unified_0_4.py), [ailig/structured_memory_loop_invariant_0_4.py](../ailig/structured_memory_loop_invariant_0_4.py)
- rust: [ailig/validator-rs/src/structured_memory_ssa_0_4.rs](../ailig/validator-rs/src/structured_memory_ssa_0_4.rs), [ailig/validator-rs/src/structured_memory_join_0_4.rs](../ailig/validator-rs/src/structured_memory_join_0_4.rs), [ailig/validator-rs/src/structured_memory_unified_0_4.rs](../ailig/validator-rs/src/structured_memory_unified_0_4.rs), [ailig/validator-rs/src/structured_memory_loop_invariant_0_4.rs](../ailig/validator-rs/src/structured_memory_loop_invariant_0_4.rs)
- tests: [ailig/tests/test_structured_memory_ssa_0_4.py](../ailig/tests/test_structured_memory_ssa_0_4.py), [ailig/tests/test_structured_memory_join_0_4.py](../ailig/tests/test_structured_memory_join_0_4.py), [ailig/tests/test_structured_memory_unified_0_4.py](../ailig/tests/test_structured_memory_unified_0_4.py), [ailig/tests/test_structured_memory_loop_invariant_0_4.py](../ailig/tests/test_structured_memory_loop_invariant_0_4.py), [ailig/tests/test_review_contracts_0_4.py](../ailig/tests/test_review_contracts_0_4.py)
- contracts: [ailig/spec/STRUCTURED_MEMORY_SSA_0_4.md](../ailig/spec/STRUCTURED_MEMORY_SSA_0_4.md), [ailig/spec/STRUCTURED_MEMORY_JOIN_0_4.md](../ailig/spec/STRUCTURED_MEMORY_JOIN_0_4.md), [ailig/spec/STRUCTURED_MEMORY_UNIFIED_0_4.md](../ailig/spec/STRUCTURED_MEMORY_UNIFIED_0_4.md)

## named-types-dispatch

Named recursive types and reusable typed abstractions

Limite: Transparent aliases and named finite indexed recursive graph bindings execute in source/CIR; indirect tables are a separately scoped pure linked extension. Generative nominal identity, closures and raw recursive pointer ABI remain absent.

Próximo: Preserve content identity and profile gates; native pointer/function ABI belongs to later milestones.

Backend nativo AILIG: `absent`.

- source: [ailig/g_bounded_parser_0_3.py](../ailig/g_bounded_parser_0_3.py), [ailig/g_structured_parser_0_3.py](../ailig/g_structured_parser_0_3.py), [ailig/examples/systems_integer.ailig](../ailig/examples/systems_integer.ailig), [ailig/g_profile_0_4.py](../ailig/g_profile_0_4.py)
- cir: ausente/não aplicável (ver limite)
- python: [ailig/source_alias_0_4.py](../ailig/source_alias_0_4.py)
- rust: [ailig/validator-rs/src/source_alias_0_4.rs](../ailig/validator-rs/src/source_alias_0_4.rs)
- tests: [ailig/tests/test_source_alias_0_4.py](../ailig/tests/test_source_alias_0_4.py), [ailig/tests/test_g_profile_0_4.py](../ailig/tests/test_g_profile_0_4.py), [ailig/tests/test_recursive_graph_0_4.py](../ailig/tests/test_recursive_graph_0_4.py), [ailig/tests/test_source_projection_budget_0_4.py](../ailig/tests/test_source_projection_budget_0_4.py)
- contracts: [ailig/spec/SOURCE_ALIAS_0_4.md](../ailig/spec/SOURCE_ALIAS_0_4.md), [ailig/adr/0010-transparent-aliases-before-recursive-types.md](../ailig/adr/0010-transparent-aliases-before-recursive-types.md), [ailig/spec/G_PROFILE_0_4.md](../ailig/spec/G_PROFILE_0_4.md), [ailig/spec/RECURSIVE_GRAPH_0_4.md](../ailig/spec/RECURSIVE_GRAPH_0_4.md)

## native-codegen

AILIG to native machine code and object files

Limite: Experimental Linux x86-64 ELF64. Scalar functions require the ailig ABI and an empty effect set. Stack memory follows its own effect contract.

Próximo: Extend native lowering under the M5 and M6 contracts and retain installed package evidence.

Backend nativo AILIG: `experimental`.

- source: [ailig/examples/m4_stack_u64.ailig](../ailig/examples/m4_stack_u64.ailig)
- cir: [ailig/structured_linked_module_0_3.py](../ailig/structured_linked_module_0_3.py), [ailig/memory_cir_0_4.py](../ailig/memory_cir_0_4.py)
- python: [ailig/backends/x86_64_scalar_0_1.py](../ailig/backends/x86_64_scalar_0_1.py), [ailig/toolchain_bundle_0_4.py](../ailig/toolchain_bundle_0_4.py)
- rust: ausente/não aplicável (ver limite)
- tests: [docs/fixtures/test_ailig_m4_scalar.py](../docs/fixtures/test_ailig_m4_scalar.py), [.github/workflows/ailig-toolchain-packages.yml](../.github/workflows/ailig-toolchain-packages.yml), [ailig/tests/test_composition_0_4.py](../ailig/tests/test_composition_0_4.py)
- contracts: [docs/AILIG_M4_SCALAR_ELF_0_1.md](../docs/AILIG_M4_SCALAR_ELF_0_1.md), [docs/AILIG_M4_ACCEPTANCE.json](../docs/AILIG_M4_ACCEPTANCE.json)

## network-abi

Typed capability-scoped network ABI

Limite: Python and Rust dispatch and replay. Host-owned connected TCP socket, one u64 exchange, no guest endpoint selection.

Próximo: Retain cross-platform recovery tests and evaluate deployment-specific guarantees separately.

Backend nativo AILIG: `absent`.

- source: [ailig/examples/m7_resources.flow](../ailig/examples/m7_resources.flow)
- cir: [ailig/hosted_flow_0_4.py](../ailig/hosted_flow_0_4.py)
- python: [ailig/hosted_resources_0_5.py](../ailig/hosted_resources_0_5.py), [ailig/g_flow_0_5.py](../ailig/g_flow_0_5.py), [ailig/flow_verified_0_5.py](../ailig/flow_verified_0_5.py)
- rust: [ailig/validator-rs/src/flow_0_5.rs](../ailig/validator-rs/src/flow_0_5.rs), [ailig/validator-rs/src/flow_host_0_5.rs](../ailig/validator-rs/src/flow_host_0_5.rs), [ailig/validator-rs/src/flow_host_0_5/trust.rs](../ailig/validator-rs/src/flow_host_0_5/trust.rs)
- tests: [ailig/tests/test_hosted_resources_0_5.py](../ailig/tests/test_hosted_resources_0_5.py), [ailig/tests/test_flow_rust_0_5.py](../ailig/tests/test_flow_rust_0_5.py), [ailig/validator-rs/tests/flow_host_0_5.rs](../ailig/validator-rs/tests/flow_host_0_5.rs)
- contracts: [ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md](../ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md), [ailig/spec/AILIG_PROFILE_ARCHITECTURE_0_2.md](../ailig/spec/AILIG_PROFILE_ARCHITECTURE_0_2.md), [ailig/spec/AILIG_M7_RESOURCES_0_5.md](../ailig/spec/AILIG_M7_RESOURCES_0_5.md), [ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md](../ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md), [ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md](../ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md), [ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md](../ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md)

## process-bootstrap

Hosted bootstrap process lifecycle and evidence

Limite: Python host adapters and independent Rust contract validation exist. They are not AILIG process syscalls, complete typed hosted ABI, kernel process control or hard per-program OS isolation.

Próximo: Specify and implement typed scoped launch/wait/cancel/result APIs with owned process identity, quotas, failures and recovery.

Backend nativo AILIG: `absent`.

- source: ausente/não aplicável (ver limite)
- cir: [ailig/async_task.py](../ailig/async_task.py), [ailig/task_process_outcome.py](../ailig/task_process_outcome.py), [ailig/process_identity.py](../ailig/process_identity.py)
- python: [ailig/real_process_adapter.py](../ailig/real_process_adapter.py), [ailig/windows_process_adapter.py](../ailig/windows_process_adapter.py), [ailig/process_adoption_windows.py](../ailig/process_adoption_windows.py)
- rust: [ailig/validator-rs/src/async_task.rs](../ailig/validator-rs/src/async_task.rs), [ailig/validator-rs/src/task_process_outcome.rs](../ailig/validator-rs/src/task_process_outcome.rs)
- tests: [ailig/tests/test_real_process_adapter.py](../ailig/tests/test_real_process_adapter.py), [ailig/tests/test_windows_process_adapter.py](../ailig/tests/test_windows_process_adapter.py), [ailig/tests/test_process_adoption_windows.py](../ailig/tests/test_process_adoption_windows.py)
- contracts: [ailig/spec/REAL_PROCESS_ADAPTER_0_1.md](../ailig/spec/REAL_PROCESS_ADAPTER_0_1.md), [ailig/spec/ASYNC_EXECUTION_MODEL_0_1.md](../ailig/spec/ASYNC_EXECUTION_MODEL_0_1.md), [ailig/spec/TASK_PROCESS_OUTCOME_0_1.md](../ailig/spec/TASK_PROCESS_OUTCOME_0_1.md)

## profile-value-source

Explicit four-profile value source projection

Limite: Versioned 0.4 effect-free source in four profiles with target-specific type/module identities, opaque literals and coordinated epoch/table control. All 430 experimental integers tested in each profile. No hardware/ambient effects/native backend; temporal memory adapters reject indirect tables/graphs.

Próximo: Require exact-head M1 acceptance and extend memory/ABI features under their own later contracts.

Backend nativo AILIG: `absent`.

- source: [ailig/g_profile_0_4.py](../ailig/g_profile_0_4.py), [ailig/examples/profile_systems_integer.ailig](../ailig/examples/profile_systems_integer.ailig)
- cir: [ailig/typed_module_0_3.py](../ailig/typed_module_0_3.py), [ailig/structured_linked_module_0_3.py](../ailig/structured_linked_module_0_3.py)
- python: [ailig/g_profile_0_4.py](../ailig/g_profile_0_4.py)
- rust: [ailig/validator-rs/src/g_profile_0_4.rs](../ailig/validator-rs/src/g_profile_0_4.rs)
- tests: [ailig/tests/test_g_profile_0_4.py](../ailig/tests/test_g_profile_0_4.py), [ailig/tests/test_profile_control_0_4.py](../ailig/tests/test_profile_control_0_4.py), [ailig/tests/test_source_projection_budget_0_4.py](../ailig/tests/test_source_projection_budget_0_4.py), [ailig/tests/test_review_contracts_0_4.py](../ailig/tests/test_review_contracts_0_4.py)
- contracts: [ailig/spec/G_PROFILE_0_4.md](../ailig/spec/G_PROFILE_0_4.md), [ailig/adr/0015-explicit-profile-value-source.md](../ailig/adr/0015-explicit-profile-value-source.md), [ailig/adr/0017-four-profile-value-control.md](../ailig/adr/0017-four-profile-value-control.md)

## project-toolchain

Modules, packages, lockfiles and interpreted builds

Limite: Reproducible offline closure and self-contained CIR builds execute through interpreters. This is not a native linker or machine-code program package.

Próximo: Unify profile-aware build inputs/targets and add object/link artifacts while preserving lock and dependency identity checks.

Backend nativo AILIG: `absent`.

- source: [ailig/g_module_set_0_2.py](../ailig/g_module_set_0_2.py), [ailig/g_structured_linker_0_3.py](../ailig/g_structured_linker_0_3.py)
- cir: [ailig/project_build_0_4.py](../ailig/project_build_0_4.py), [ailig/structured_project_0_3.py](../ailig/structured_project_0_3.py), [ailig/structured_resolved_project_0_4.py](../ailig/structured_resolved_project_0_4.py)
- python: [ailig/project_build_0_4.py](../ailig/project_build_0_4.py), [ailig/project_lock_0_1.py](../ailig/project_lock_0_1.py), [ailig/structured_dependency_solver_0_4.py](../ailig/structured_dependency_solver_0_4.py), [ailig/structured_package_store_0_3.py](../ailig/structured_package_store_0_3.py)
- rust: [ailig/validator-rs/src/project_build_0_4.rs](../ailig/validator-rs/src/project_build_0_4.rs), [ailig/validator-rs/src/project_lock_0_1.rs](../ailig/validator-rs/src/project_lock_0_1.rs), [ailig/validator-rs/src/structured_dependency_solver_0_4.rs](../ailig/validator-rs/src/structured_dependency_solver_0_4.rs), [ailig/validator-rs/src/structured_package_store_0_3.rs](../ailig/validator-rs/src/structured_package_store_0_3.rs)
- tests: [ailig/tests/test_structured_project_0_3.py](../ailig/tests/test_structured_project_0_3.py), [ailig/tests/test_structured_package_store_0_3.py](../ailig/tests/test_structured_package_store_0_3.py), [ailig/tests/test_structured_resolved_project_0_4.py](../ailig/tests/test_structured_resolved_project_0_4.py)
- contracts: [ailig/spec/PROJECT_BUILD_0_4.md](../ailig/spec/PROJECT_BUILD_0_4.md), [ailig/spec/MODULE_IMPORTS_0_2.md](../ailig/spec/MODULE_IMPORTS_0_2.md), [ailig/spec/STRUCTURED_PACKAGES_0_3.md](../ailig/spec/STRUCTURED_PACKAGES_0_3.md)

## recursive-indexed-graphs

Named finite recursive graphs through typed indexed indirection

Limite: Finite name+shape+capacity bindings, graph/ref values and six immutable operations execute in linked four-profile value runtimes. Capacity<=64, node view<=1024 semantic bytes; scoped symbols and relative indices permit sharing/cycles without host recursion. Not raw pointers/provenance, native ABI or generative nominal types; bounded/standalone/temporal-memory paths explicitly reject graphs.

Próximo: Require exact-head M1 acceptance; native/M2 memory lowering remains separate and explicitly unsupported.

Backend nativo AILIG: `absent`.

- source: [ailig/g_structured_parser_0_3.py](../ailig/g_structured_parser_0_3.py), [ailig/g_profile_0_4.py](../ailig/g_profile_0_4.py), [ailig/examples/recursive_graph_cycle.ailig](../ailig/examples/recursive_graph_cycle.ailig), [ailig/examples/recursive_graph_walk.ailig](../ailig/examples/recursive_graph_walk.ailig)
- cir: [ailig/recursive_graph_0_4.py](../ailig/recursive_graph_0_4.py), [ailig/schemas/recursive-graph-type-0.4.schema.json](../ailig/schemas/recursive-graph-type-0.4.schema.json)
- python: [ailig/recursive_graph_0_4.py](../ailig/recursive_graph_0_4.py), [ailig/result_value_0_3.py](../ailig/result_value_0_3.py), [ailig/structured_linked_executor_0_3.py](../ailig/structured_linked_executor_0_3.py)
- rust: [ailig/validator-rs/src/recursive_graph_0_4.rs](../ailig/validator-rs/src/recursive_graph_0_4.rs), [ailig/validator-rs/src/structured_linked_0_3.rs](../ailig/validator-rs/src/structured_linked_0_3.rs)
- tests: [ailig/tests/test_recursive_graph_0_4.py](../ailig/tests/test_recursive_graph_0_4.py)
- contracts: [ailig/spec/RECURSIVE_GRAPH_0_4.md](../ailig/spec/RECURSIVE_GRAPH_0_4.md), [ailig/adr/0016-finite-named-indexed-recursive-graphs.md](../ailig/adr/0016-finite-named-indexed-recursive-graphs.md)

## reference-documentation

Consolidated normative reference and executable inventory

Limite: Consolidated capability reference and deterministic source/CIR/executor/test inventory are implemented. Versioned specs retain explicitly qualified historical scope; this is not a complete future language manual or semantic promotion. M0 requires exact-head CI evidence.

Próximo: Keep source/CIR/reference/backend/test/profile coverage explicit, resolve historical-status ambiguities and update evidence on actual implementation changes.

Backend nativo AILIG: `not-applicable`.

- source: ausente/não aplicável (ver limite)
- cir: ausente/não aplicável (ver limite)
- python: [ailig/normative_matrix_0_1.py](../ailig/normative_matrix_0_1.py), [ailig/profile_compatibility_matrix_0_3.py](../ailig/profile_compatibility_matrix_0_3.py), [ailig/language_inventory_0_1.py](../ailig/language_inventory_0_1.py)
- rust: ausente/não aplicável (ver limite)
- tests: [ailig/tests/test_normative_matrix_0_1.py](../ailig/tests/test_normative_matrix_0_1.py), [ailig/tests/test_profile_compatibility_matrix_0_3.py](../ailig/tests/test_profile_compatibility_matrix_0_3.py), [ailig/tests/test_language_inventory_0_1.py](../ailig/tests/test_language_inventory_0_1.py), [ailig/tests/test_review_contracts_0_4.py](../ailig/tests/test_review_contracts_0_4.py)
- contracts: [ailig/spec/CHARTER.md](../ailig/spec/CHARTER.md), [ailig/spec/NORMATIVE_MATRIX_0_1.md](../ailig/spec/NORMATIVE_MATRIX_0_1.md), [ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md](../ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md), [AILIG_RESEARCH_AND_ROADMAP.md](../AILIG_RESEARCH_AND_ROADMAP.md)

## reference-pointer-slice

Typed references, raw pointers and slices

Limite: Bounded interpreted typed memory source/CIR subset: private provenance, references, pointers and slices through calls/storage/joins. Pure permits shared static reads, slices exclude pure, raw pointers require systems/freestanding. Explicit allocation ownership and borrow/move call mode; dynamic loan checks, not a static linear-type proof. No host dereference, native ABI/backend or external hardware validation. Exact-revision CI and installed-package acceptance remain separate from implementation support.

Próximo: Complete M2 acceptance checks and independent installed package execution before milestone closure.

Backend nativo AILIG: `absent`.

- source: [ailig/g_memory_0_4.py](../ailig/g_memory_0_4.py), [ailig/validator-rs/src/g_memory_0_4.rs](../ailig/validator-rs/src/g_memory_0_4.rs)
- cir: [ailig/type_system_0_2.py](../ailig/type_system_0_2.py), [ailig/type_system_0_3.py](../ailig/type_system_0_3.py), [ailig/memory_access_plan_0_3.py](../ailig/memory_access_plan_0_3.py), [ailig/memory_cir_0_4.py](../ailig/memory_cir_0_4.py), [ailig/memory_operations_0_4.py](../ailig/memory_operations_0_4.py), [ailig/memory_values_0_4.py](../ailig/memory_values_0_4.py)
- python: [ailig/validator.py](../ailig/validator.py), [ailig/memory_access_plan_0_3.py](../ailig/memory_access_plan_0_3.py), [ailig/physical_layout_0_4.py](../ailig/physical_layout_0_4.py), [ailig/physical_codec_0_4.py](../ailig/physical_codec_0_4.py), [ailig/provenance_memory_0_4.py](../ailig/provenance_memory_0_4.py), [ailig/provenance_trace_0_4.py](../ailig/provenance_trace_0_4.py), [ailig/memory_execution_0_4.py](../ailig/memory_execution_0_4.py), [ailig/memory_json_0_4.py](../ailig/memory_json_0_4.py), [ailig/structured_linked_executor_0_3.py](../ailig/structured_linked_executor_0_3.py)
- rust: [ailig/validator-rs/src/type_system_0_2.rs](../ailig/validator-rs/src/type_system_0_2.rs), [ailig/validator-rs/src/type_system_0_3.rs](../ailig/validator-rs/src/type_system_0_3.rs), [ailig/validator-rs/src/memory_access_plan_0_3.rs](../ailig/validator-rs/src/memory_access_plan_0_3.rs), [ailig/validator-rs/src/physical_layout_0_4.rs](../ailig/validator-rs/src/physical_layout_0_4.rs), [ailig/validator-rs/src/physical_codec_0_4.rs](../ailig/validator-rs/src/physical_codec_0_4.rs), [ailig/validator-rs/src/provenance_memory_0_4.rs](../ailig/validator-rs/src/provenance_memory_0_4.rs), [ailig/validator-rs/src/memory_execution_0_4.rs](../ailig/validator-rs/src/memory_execution_0_4.rs), [ailig/validator-rs/src/memory_json_0_4.rs](../ailig/validator-rs/src/memory_json_0_4.rs), [ailig/validator-rs/src/memory_cir_0_4.rs](../ailig/validator-rs/src/memory_cir_0_4.rs), [ailig/validator-rs/src/memory_operations_0_4.rs](../ailig/validator-rs/src/memory_operations_0_4.rs), [ailig/validator-rs/src/memory_values_0_4.rs](../ailig/validator-rs/src/memory_values_0_4.rs), [ailig/validator-rs/src/structured_linked_0_3.rs](../ailig/validator-rs/src/structured_linked_0_3.rs)
- tests: [ailig/tests/test_type_system_0_2.py](../ailig/tests/test_type_system_0_2.py), [ailig/tests/test_type_system_0_3.py](../ailig/tests/test_type_system_0_3.py), [ailig/tests/test_memory_access_plan_0_3.py](../ailig/tests/test_memory_access_plan_0_3.py), [ailig/tests/test_physical_layout_0_4.py](../ailig/tests/test_physical_layout_0_4.py), [ailig/tests/test_physical_codec_0_4.py](../ailig/tests/test_physical_codec_0_4.py), [ailig/tests/test_provenance_memory_0_4.py](../ailig/tests/test_provenance_memory_0_4.py), [ailig/tests/test_provenance_trace_0_4.py](../ailig/tests/test_provenance_trace_0_4.py), [ailig/tests/test_memory_execution_0_4.py](../ailig/tests/test_memory_execution_0_4.py)
- contracts: [ailig/spec/TYPE_SYSTEM_0_2.md](../ailig/spec/TYPE_SYSTEM_0_2.md), [ailig/spec/MEMORY_MODEL_0_3.md](../ailig/spec/MEMORY_MODEL_0_3.md), [ailig/spec/LANGUAGE_TYPE_REGISTRY_0_3.json](../ailig/spec/LANGUAGE_TYPE_REGISTRY_0_3.json), [ailig/spec/PHYSICAL_LAYOUT_0_4.md](../ailig/spec/PHYSICAL_LAYOUT_0_4.md), [ailig/adr/0021-explicit-physical-data-layouts.md](../ailig/adr/0021-explicit-physical-data-layouts.md), [ailig/schemas/physical-layout-0.4.schema.json](../ailig/schemas/physical-layout-0.4.schema.json), [ailig/spec/PROVENANCE_MEMORY_0_4.md](../ailig/spec/PROVENANCE_MEMORY_0_4.md), [ailig/schemas/provenance-memory-trace-0.4.schema.json](../ailig/schemas/provenance-memory-trace-0.4.schema.json), [ailig/schemas/provenance-memory-state-0.4.schema.json](../ailig/schemas/provenance-memory-state-0.4.schema.json), [ailig/schemas/provenance-memory-receipt-0.4.schema.json](../ailig/schemas/provenance-memory-receipt-0.4.schema.json), [ailig/spec/MEMORY_EXECUTION_0_4.md](../ailig/spec/MEMORY_EXECUTION_0_4.md), [ailig/spec/G_MEMORY_0_4.md](../ailig/spec/G_MEMORY_0_4.md), [ailig/adr/0022-typed-memory-cir-and-source.md](../ailig/adr/0022-typed-memory-cir-and-source.md), [ailig/schemas/structured-memory-function-body-0.4.schema.json](../ailig/schemas/structured-memory-function-body-0.4.schema.json), [ailig/schemas/structured-memory-module-0.4.schema.json](../ailig/schemas/structured-memory-module-0.4.schema.json), [ailig/schemas/structured-memory-program-0.4.schema.json](../ailig/schemas/structured-memory-program-0.4.schema.json), [ailig/schemas/structured-memory-execution-receipt-0.4.schema.json](../ailig/schemas/structured-memory-execution-receipt-0.4.schema.json), [ailig/schemas/g-memory-source-map-0.4.schema.json](../ailig/schemas/g-memory-source-map-0.4.schema.json)

## reproducible-soft-floats

Reproducible software floating point

Limite: Explicit reproducible-soft f32/f64 arithmetic, predicates and conversions; outside original shared freeze. This is not strict-ieee/target-native backend support.

Próximo: Retain independent numerical campaigns and specify target lowering and runtime dependencies for native targets.

Backend nativo AILIG: `absent`.

- source: [ailig/g_structured_parser_0_3.py](../ailig/g_structured_parser_0_3.py)
- cir: [ailig/float_bounded_0_4.py](../ailig/float_bounded_0_4.py)
- python: [ailig/soft_float_0_4.py](../ailig/soft_float_0_4.py), [ailig/float_bounded_0_4.py](../ailig/float_bounded_0_4.py)
- rust: [ailig/validator-rs/src/soft_float_0_4.rs](../ailig/validator-rs/src/soft_float_0_4.rs), [ailig/validator-rs/src/float_bounded_0_4.rs](../ailig/validator-rs/src/float_bounded_0_4.rs)
- tests: [ailig/tests/test_float_structured_0_4.py](../ailig/tests/test_float_structured_0_4.py), [ailig/tests/test_float_conversions_0_4.py](../ailig/tests/test_float_conversions_0_4.py), [ailig/tests/test_float_native_differential_0_4.py](../ailig/tests/test_float_native_differential_0_4.py), [ailig/tests/test_float_profile_conformance_0_4.py](../ailig/tests/test_float_profile_conformance_0_4.py)
- contracts: [ailig/spec/FLOATING_POINT_REPRODUCIBLE_0_4.md](../ailig/spec/FLOATING_POINT_REPRODUCIBLE_0_4.md), [ailig/spec/FLOATING_POINT_CONVERSIONS_0_4.md](../ailig/spec/FLOATING_POINT_CONVERSIONS_0_4.md)

## shared-core

Frozen effect-free typed core

Limite: 141 effect-free operations; booleans, fixed-width integers, bounded bytes/string and structural products/sums/Result. Shared semantics across profiles does not provide systems effects or native execution. CFG and call graphs are acyclic. Reference linked-call paths are capped at 64 frames by ADR 0014.

Próximo: Preserve canonical identities and differential evidence while adding versioned systems extensions.

Backend nativo AILIG: `absent`.

- source: [ailig/g_structured_parser_0_3.py](../ailig/g_structured_parser_0_3.py), [ailig/g_profile_0_4.py](../ailig/g_profile_0_4.py)
- cir: [ailig/typed_function_body_0_3.py](../ailig/typed_function_body_0_3.py), [ailig/structured_control_flow_0_3.py](../ailig/structured_control_flow_0_3.py), [ailig/structured_linked_module_0_3.py](../ailig/structured_linked_module_0_3.py)
- python: [ailig/structured_executor_0_3.py](../ailig/structured_executor_0_3.py), [ailig/structured_linked_executor_0_3.py](../ailig/structured_linked_executor_0_3.py), [ailig/result_value_0_3.py](../ailig/result_value_0_3.py)
- rust: [ailig/validator-rs/src/typed_function_body_0_3.rs](../ailig/validator-rs/src/typed_function_body_0_3.rs), [ailig/validator-rs/src/structured_control_flow_0_3.rs](../ailig/validator-rs/src/structured_control_flow_0_3.rs), [ailig/validator-rs/src/structured_linked_0_3.rs](../ailig/validator-rs/src/structured_linked_0_3.rs)
- tests: [ailig/tests/test_pure_freeze_conformance_0_3.py](../ailig/tests/test_pure_freeze_conformance_0_3.py), [ailig/tests/test_profile_compatibility_matrix_0_3.py](../ailig/tests/test_profile_compatibility_matrix_0_3.py), [ailig/tests/test_algebraic_cir_0_3.py](../ailig/tests/test_algebraic_cir_0_3.py), [ailig/tests/test_result_cir_0_3.py](../ailig/tests/test_result_cir_0_3.py), [ailig/tests/test_fixed_width_integer_value_0_3.py](../ailig/tests/test_fixed_width_integer_value_0_3.py), [ailig/tests/test_g_profile_0_4.py](../ailig/tests/test_g_profile_0_4.py), [ailig/tests/test_source_projection_budget_0_4.py](../ailig/tests/test_source_projection_budget_0_4.py)
- contracts: [ailig/spec/PROFILE_COMPATIBILITY_MATRIX_0_3.json](../ailig/spec/PROFILE_COMPATIBILITY_MATRIX_0_3.json), [ailig/spec/PURE_FREEZE_CONFORMANCE_0_3.md](../ailig/spec/PURE_FREEZE_CONFORMANCE_0_3.md), [ailig/spec/G_PROFILE_0_4.md](../ailig/spec/G_PROFILE_0_4.md)

## systems-hardware

Atomics, volatile, MMIO and processor operations

Limite: Specialized ABI cells on x86-64 write-back RAM. Structured atomics run sequentially in both interpreters. Native freestanding control flow requires unique stack cells and identical provenance at joins. Shared task plans lower to specialized sequences with bounded SC and x86-64 TSO exploration. Typed platform intrinsics emit ELF. Privileged operations are inspected only. Two contexts use private simulated frame banks. Up to eight simulated DMA queues use private buffers, whole-buffer synchronization, one outstanding cycle per queue and non-preemptive interrupt arbitration. Python specializes atomic-only memory CIR across direct borrows, jumps and static branches with identical slot origins at joins. Python TSO exploration and native x86-64 support nested and successive branches with up to two atomic origins per comparison and 256 path pairs. Internal native calls can return a dynamically selected borrowed unique u64 reference. Overlapping possible origins are conservatively rejected at calls and edges. Abstract MMU simulation uses one address space, 16 private frames and explicit TLB invalidation.

Próximo: Expand hardware evidence beyond the M6 RAM mailbox and INT3.

Backend nativo AILIG: `experimental`.

- source: [ailig/examples/m5_atomic_u64.ailig](../ailig/examples/m5_atomic_u64.ailig), [ailig/examples/m5_structured_cas_u64.ailig](../ailig/examples/m5_structured_cas_u64.ailig), [ailig/examples/m5_atomic_flow.ailig](../ailig/examples/m5_atomic_flow.ailig), [ailig/examples/m5_shared_0.ailig](../ailig/examples/m5_shared_0.ailig), [ailig/examples/m5_shared_1.ailig](../ailig/examples/m5_shared_1.ailig), [ailig/examples/m5_shared_tasks.json](../ailig/examples/m5_shared_tasks.json), [ailig/examples/m5_device_trace.json](../ailig/examples/m5_device_trace.json), [ailig/examples/m5_dma_trace.json](../ailig/examples/m5_dma_trace.json), [ailig/examples/m5_dma_irq.json](../ailig/examples/m5_dma_irq.json), [ailig/examples/m5_dma_queues.json](../ailig/examples/m5_dma_queues.json), [ailig/examples/m5_shared_tso.json](../ailig/examples/m5_shared_tso.json), [ailig/examples/m5_shared_cir.ailig](../ailig/examples/m5_shared_cir.ailig), [ailig/examples/m5_shared_bindings.json](../ailig/examples/m5_shared_bindings.json), [ailig/examples/m5_shared_branch.ailig](../ailig/examples/m5_shared_branch.ailig), [ailig/examples/m5_shared_dynamic.ailig](../ailig/examples/m5_shared_dynamic.ailig), [ailig/examples/m5_shared_dynamic.json](../ailig/examples/m5_shared_dynamic.json), [ailig/examples/m5_shared_nested.ailig](../ailig/examples/m5_shared_nested.ailig), [ailig/examples/m5_shared_paired.ailig](../ailig/examples/m5_shared_paired.ailig), [ailig/examples/m5_return_borrow.ailig](../ailig/examples/m5_return_borrow.ailig), [ailig/examples/m5_select_borrow.ailig](../ailig/examples/m5_select_borrow.ailig), [ailig/examples/m5_mmu.json](../ailig/examples/m5_mmu.json), [ailig/examples/m5_platform.json](../ailig/examples/m5_platform.json)
- cir: [ailig/backends/x86_64_scalar_0_1.py](../ailig/backends/x86_64_scalar_0_1.py), [ailig/memory_cir_0_4.py](../ailig/memory_cir_0_4.py), [ailig/memory_operations_0_4.py](../ailig/memory_operations_0_4.py)
- python: [ailig/backends/x86_64_scalar_0_1.py](../ailig/backends/x86_64_scalar_0_1.py), [ailig/memory_execution_0_4.py](../ailig/memory_execution_0_4.py), [ailig/g_memory_0_4.py](../ailig/g_memory_0_4.py), [ailig/shared_memory_0_4.py](../ailig/shared_memory_0_4.py), [ailig/device_memory_0_4.py](../ailig/device_memory_0_4.py), [ailig/dma_memory_0_4.py](../ailig/dma_memory_0_4.py), [ailig/shared_cir_0_4.py](../ailig/shared_cir_0_4.py), [ailig/mmu_memory_0_4.py](../ailig/mmu_memory_0_4.py), [ailig/platform_memory_0_4.py](../ailig/platform_memory_0_4.py)
- rust: [ailig/validator-rs/src/memory_operations_0_4.rs](../ailig/validator-rs/src/memory_operations_0_4.rs), [ailig/validator-rs/src/memory_execution_0_4.rs](../ailig/validator-rs/src/memory_execution_0_4.rs), [ailig/validator-rs/src/check_source.rs](../ailig/validator-rs/src/check_source.rs), [ailig/validator-rs/src/device_memory_0_4.rs](../ailig/validator-rs/src/device_memory_0_4.rs), [ailig/validator-rs/src/dma_memory_0_4.rs](../ailig/validator-rs/src/dma_memory_0_4.rs), [ailig/validator-rs/src/mmu_memory_0_4.rs](../ailig/validator-rs/src/mmu_memory_0_4.rs)
- tests: [docs/fixtures/check_ailig_m5_atomic_u64.sh](../docs/fixtures/check_ailig_m5_atomic_u64.sh), [docs/fixtures/emit_ailig_m5_atomic_u64.py](../docs/fixtures/emit_ailig_m5_atomic_u64.py), [docs/fixtures/ailig_m5_atomic_u64.c](../docs/fixtures/ailig_m5_atomic_u64.c), [ailig/tests/test_memory_execution_0_4.py](../ailig/tests/test_memory_execution_0_4.py), [ailig/tests/test_composition_0_4.py](../ailig/tests/test_composition_0_4.py), [docs/fixtures/test_ailig_m4_scalar.py](../docs/fixtures/test_ailig_m4_scalar.py), [ailig/tests/test_shared_memory_0_4.py](../ailig/tests/test_shared_memory_0_4.py), [docs/fixtures/test_ailig_m5_shared.py](../docs/fixtures/test_ailig_m5_shared.py), [docs/fixtures/ailig_m5_shared.c](../docs/fixtures/ailig_m5_shared.c), [ailig/tests/test_device_memory_0_4.py](../ailig/tests/test_device_memory_0_4.py), [ailig/tests/test_dma_memory_0_4.py](../ailig/tests/test_dma_memory_0_4.py)
- contracts: [ailig/spec/AILIG_M5_ATOMIC_U64_0_1.md](../ailig/spec/AILIG_M5_ATOMIC_U64_0_1.md), [ailig/spec/MEMORY_MODEL_0_3.md](../ailig/spec/MEMORY_MODEL_0_3.md), [ailig/adr/0025-shared-sc-oracle.md](../ailig/adr/0025-shared-sc-oracle.md), [ailig/adr/0026-shared-tasks-and-device-traces.md](../ailig/adr/0026-shared-tasks-and-device-traces.md), [ailig/adr/0027-dma-handoff.md](../ailig/adr/0027-dma-handoff.md), [ailig/adr/0028-dma-irq.md](../ailig/adr/0028-dma-irq.md), [ailig/adr/0029-dma-queues.md](../ailig/adr/0029-dma-queues.md), [ailig/adr/0030-shared-x86-tso.md](../ailig/adr/0030-shared-x86-tso.md), [ailig/adr/0031-shared-cir.md](../ailig/adr/0031-shared-cir.md), [ailig/adr/0032-shared-branches.md](../ailig/adr/0032-shared-branches.md), [ailig/adr/0033-dynamic-shared.md](../ailig/adr/0033-dynamic-shared.md), [ailig/adr/0034-nested-shared.md](../ailig/adr/0034-nested-shared.md), [ailig/adr/0035-paired-observations.md](../ailig/adr/0035-paired-observations.md), [ailig/adr/0036-borrowed-returns.md](../ailig/adr/0036-borrowed-returns.md), [ailig/adr/0037-selected-borrows.md](../ailig/adr/0037-selected-borrows.md), [ailig/adr/0038-mmu-simulation.md](../ailig/adr/0038-mmu-simulation.md), [ailig/spec/AILIG_M5_PLATFORM_0_1.md](../ailig/spec/AILIG_M5_PLATFORM_0_1.md)

## systems-integer-operations

Bit operations and explicit integer modes

Limite: 430 experimental integer operations execute in independent Python/Rust runtimes and four-profile value source projections. They do not expand the shared freeze, provide hardware lowering or complete the other M1 obligations.

Próximo: Require exact-revision CI and retain negative/differential coverage; continue named types, dispatch and long-lived source control flow separately.

Backend nativo AILIG: `absent`.

- source: [ailig/g_structured_parser_0_3.py](../ailig/g_structured_parser_0_3.py), [ailig/g_bounded_parser_0_3.py](../ailig/g_bounded_parser_0_3.py), [ailig/g_profile_0_4.py](../ailig/g_profile_0_4.py)
- cir: [ailig/typed_function_body_0_3.py](../ailig/typed_function_body_0_3.py), [ailig/structured_control_flow_0_3.py](../ailig/structured_control_flow_0_3.py)
- python: [ailig/systems_integer_0_4.py](../ailig/systems_integer_0_4.py), [ailig/structured_linked_executor_0_3.py](../ailig/structured_linked_executor_0_3.py)
- rust: [ailig/validator-rs/src/systems_integer_0_4.rs](../ailig/validator-rs/src/systems_integer_0_4.rs), [ailig/validator-rs/src/structured_control_flow_0_3.rs](../ailig/validator-rs/src/structured_control_flow_0_3.rs)
- tests: [ailig/tests/test_systems_integer_0_4.py](../ailig/tests/test_systems_integer_0_4.py), [ailig/tests/test_systems_integer_language_0_4.py](../ailig/tests/test_systems_integer_language_0_4.py), [ailig/tests/test_g_profile_0_4.py](../ailig/tests/test_g_profile_0_4.py), [ailig/tests/test_source_projection_budget_0_4.py](../ailig/tests/test_source_projection_budget_0_4.py)
- contracts: [ailig/spec/SYSTEMS_INTEGER_0_4.md](../ailig/spec/SYSTEMS_INTEGER_0_4.md), [ailig/adr/0009-m1-integer-candidate.md](../ailig/adr/0009-m1-integer-candidate.md), [ailig/spec/G_PROFILE_0_4.md](../ailig/spec/G_PROFILE_0_4.md)

## target-abi

Initial target, ABI and lowering contract

Limite: M3 defines accepted target layout, calling convention, relocations and lowering for a bounded x86-64 substrate. General startup and other targets are outside the contract.

Próximo: Retain M3 ABI fixtures and extend target coverage as required by M5 and M6.

Backend nativo AILIG: `absent`.

- source: ausente/não aplicável (ver limite)
- cir: ausente/não aplicável (ver limite)
- python: ausente/não aplicável (ver limite)
- rust: ausente/não aplicável (ver limite)
- tests: [docs/fixtures/check_ailig_m3_abi.sh](../docs/fixtures/check_ailig_m3_abi.sh), [docs/fixtures/test_ailig_m3_plan.py](../docs/fixtures/test_ailig_m3_plan.py), [docs/fixtures/test_ailig_m3_cir.py](../docs/fixtures/test_ailig_m3_cir.py)
- contracts: [docs/AILIG_M3_TARGET_ABI_LOWERING_0_1.md](../docs/AILIG_M3_TARGET_ABI_LOWERING_0_1.md), [docs/AILIG_M3_ACCEPTANCE.json](../docs/AILIG_M3_ACCEPTANCE.json), [docs/fixtures/ailig_m3_target_abi_0_1.json](../docs/fixtures/ailig_m3_target_abi_0_1.json)

## trust-release

Structured package trust and registry recovery

Limite: Threshold Ed25519 verification, authenticated key rotation and content-addressed registry generations execute. Signing/key custody stays outside validator; this is not proof of signed public toolchain distribution.

Próximo: Integrate release policy with supported distribution and provenance while preserving external hardened key custody and replayable verification.

Backend nativo AILIG: `not-applicable`.

- source: ausente/não aplicável (ver limite)
- cir: [ailig/structured_release_trust_0_4.py](../ailig/structured_release_trust_0_4.py)
- python: [ailig/structured_release_trust_0_4.py](../ailig/structured_release_trust_0_4.py), [ailig/trusted_release_registry_store_0_4.py](../ailig/trusted_release_registry_store_0_4.py)
- rust: [ailig/validator-rs/src/structured_release_trust_0_4.rs](../ailig/validator-rs/src/structured_release_trust_0_4.rs), [ailig/validator-rs/src/trusted_release_registry_store_0_4.rs](../ailig/validator-rs/src/trusted_release_registry_store_0_4.rs)
- tests: [ailig/tests/test_structured_release_trust_0_4.py](../ailig/tests/test_structured_release_trust_0_4.py), [ailig/tests/test_trusted_release_registry_store_0_4.py](../ailig/tests/test_trusted_release_registry_store_0_4.py)
- contracts: [ailig/spec/STRUCTURED_RELEASE_TRUST_0_4.md](../ailig/spec/STRUCTURED_RELEASE_TRUST_0_4.md)

## typed-source

AILIG-G source, formatting and source maps

Limite: Typed source compiles/formats and maps to canonical structured CIR; structured frontend requires profile pure. No complete systems/freestanding source surface.

Próximo: Expose admitted profile-specific operations through source and typed graph with lossless projection, diagnostics and source maps.

Backend nativo AILIG: `absent`.

- source: [ailig/g_structured_parser_0_3.py](../ailig/g_structured_parser_0_3.py), [ailig/g_bounded_parser_0_3.py](../ailig/g_bounded_parser_0_3.py), [ailig/g_function_parser_0_2.py](../ailig/g_function_parser_0_2.py)
- cir: [ailig/g_structured_source_map_0_3.py](../ailig/g_structured_source_map_0_3.py), [ailig/g_structured_transaction_0_3.py](../ailig/g_structured_transaction_0_3.py)
- python: [ailig/g_structured_parser_0_3.py](../ailig/g_structured_parser_0_3.py), [ailig/g_structured_source_map_0_3.py](../ailig/g_structured_source_map_0_3.py), [ailig/g_structured_transaction_0_3.py](../ailig/g_structured_transaction_0_3.py)
- rust: [ailig/validator-rs/src/g_structured_parser_0_3.rs](../ailig/validator-rs/src/g_structured_parser_0_3.rs), [ailig/validator-rs/src/g_structured_source_map_0_3.rs](../ailig/validator-rs/src/g_structured_source_map_0_3.rs), [ailig/validator-rs/src/g_structured_transaction_0_3.rs](../ailig/validator-rs/src/g_structured_transaction_0_3.rs)
- tests: [ailig/tests/test_g_structured_parser_0_3.py](../ailig/tests/test_g_structured_parser_0_3.py), [ailig/tests/test_rust_g_structured_transaction_batch_cli_0_3.py](../ailig/tests/test_rust_g_structured_transaction_batch_cli_0_3.py)
- contracts: [ailig/spec/AILIG_G_STRUCTURED_0_3.md](../ailig/spec/AILIG_G_STRUCTURED_0_3.md), [ailig/spec/SOURCE_MAP_0_1.md](../ailig/spec/SOURCE_MAP_0_1.md)

## unicode-char

Unicode scalar values and operations

Limite: Unicode scalars and explicit conversions execute; char is outside the original shared-core primitive freeze.

Próximo: Keep frontend, conversion and backend lowering coverage explicit rather than infer promotion from registry availability.

Backend nativo AILIG: `absent`.

- source: [ailig/g_structured_parser_0_3.py](../ailig/g_structured_parser_0_3.py)
- cir: [ailig/typed_function_body_0_3.py](../ailig/typed_function_body_0_3.py)
- python: [ailig/char_semantics_0_3.py](../ailig/char_semantics_0_3.py), [ailig/structured_linked_executor_0_3.py](../ailig/structured_linked_executor_0_3.py)
- rust: [ailig/validator-rs/src/char_semantics_0_3.rs](../ailig/validator-rs/src/char_semantics_0_3.rs), [ailig/validator-rs/src/typed_function_body_0_3.rs](../ailig/validator-rs/src/typed_function_body_0_3.rs)
- tests: [ailig/tests/test_char_semantics_0_3.py](../ailig/tests/test_char_semantics_0_3.py), [ailig/tests/test_char_language_0_3.py](../ailig/tests/test_char_language_0_3.py)
- contracts: [ailig/spec/CHAR_SEMANTICS_0_3.md](../ailig/spec/CHAR_SEMANTICS_0_3.md)

## unit-address

Registered unit and target address types

Limite: Unit is null in all profiles; address is target-width unsigned integer in systems/freestanding only. Typed source/CIR constants, conversions, returns and physical storage in memory-0.4; not part of the unchanged shared freeze. No native ABI/backend.

Próximo: Native lowering is governed by M3/M4; retain profile/target and differential tests.

Backend nativo AILIG: `absent`.

- source: [ailig/g_memory_0_4.py](../ailig/g_memory_0_4.py), [ailig/validator-rs/src/g_memory_0_4.rs](../ailig/validator-rs/src/g_memory_0_4.rs)
- cir: [ailig/memory_access_plan_0_3.py](../ailig/memory_access_plan_0_3.py), [ailig/memory_cir_0_4.py](../ailig/memory_cir_0_4.py), [ailig/memory_operations_0_4.py](../ailig/memory_operations_0_4.py), [ailig/memory_values_0_4.py](../ailig/memory_values_0_4.py), [ailig/type_system_0_2.py](../ailig/type_system_0_2.py), [ailig/type_system_0_3.py](../ailig/type_system_0_3.py)
- python: [ailig/memory_access_plan_0_3.py](../ailig/memory_access_plan_0_3.py), [ailig/memory_execution_0_4.py](../ailig/memory_execution_0_4.py), [ailig/memory_json_0_4.py](../ailig/memory_json_0_4.py), [ailig/physical_codec_0_4.py](../ailig/physical_codec_0_4.py), [ailig/physical_layout_0_4.py](../ailig/physical_layout_0_4.py), [ailig/provenance_memory_0_4.py](../ailig/provenance_memory_0_4.py), [ailig/provenance_trace_0_4.py](../ailig/provenance_trace_0_4.py), [ailig/structured_linked_executor_0_3.py](../ailig/structured_linked_executor_0_3.py), [ailig/validator.py](../ailig/validator.py)
- rust: [ailig/validator-rs/src/memory_access_plan_0_3.rs](../ailig/validator-rs/src/memory_access_plan_0_3.rs), [ailig/validator-rs/src/memory_cir_0_4.rs](../ailig/validator-rs/src/memory_cir_0_4.rs), [ailig/validator-rs/src/memory_execution_0_4.rs](../ailig/validator-rs/src/memory_execution_0_4.rs), [ailig/validator-rs/src/memory_json_0_4.rs](../ailig/validator-rs/src/memory_json_0_4.rs), [ailig/validator-rs/src/memory_operations_0_4.rs](../ailig/validator-rs/src/memory_operations_0_4.rs), [ailig/validator-rs/src/memory_values_0_4.rs](../ailig/validator-rs/src/memory_values_0_4.rs), [ailig/validator-rs/src/physical_codec_0_4.rs](../ailig/validator-rs/src/physical_codec_0_4.rs), [ailig/validator-rs/src/physical_layout_0_4.rs](../ailig/validator-rs/src/physical_layout_0_4.rs), [ailig/validator-rs/src/provenance_memory_0_4.rs](../ailig/validator-rs/src/provenance_memory_0_4.rs), [ailig/validator-rs/src/structured_linked_0_3.rs](../ailig/validator-rs/src/structured_linked_0_3.rs), [ailig/validator-rs/src/type_system_0_2.rs](../ailig/validator-rs/src/type_system_0_2.rs), [ailig/validator-rs/src/type_system_0_3.rs](../ailig/validator-rs/src/type_system_0_3.rs)
- tests: [ailig/tests/test_memory_access_plan_0_3.py](../ailig/tests/test_memory_access_plan_0_3.py), [ailig/tests/test_memory_execution_0_4.py](../ailig/tests/test_memory_execution_0_4.py), [ailig/tests/test_physical_codec_0_4.py](../ailig/tests/test_physical_codec_0_4.py), [ailig/tests/test_physical_layout_0_4.py](../ailig/tests/test_physical_layout_0_4.py), [ailig/tests/test_provenance_memory_0_4.py](../ailig/tests/test_provenance_memory_0_4.py), [ailig/tests/test_provenance_trace_0_4.py](../ailig/tests/test_provenance_trace_0_4.py), [ailig/tests/test_type_system_0_2.py](../ailig/tests/test_type_system_0_2.py), [ailig/tests/test_type_system_0_3.py](../ailig/tests/test_type_system_0_3.py)
- contracts: [ailig/adr/0021-explicit-physical-data-layouts.md](../ailig/adr/0021-explicit-physical-data-layouts.md), [ailig/adr/0022-typed-memory-cir-and-source.md](../ailig/adr/0022-typed-memory-cir-and-source.md), [ailig/schemas/g-memory-source-map-0.4.schema.json](../ailig/schemas/g-memory-source-map-0.4.schema.json), [ailig/schemas/physical-layout-0.4.schema.json](../ailig/schemas/physical-layout-0.4.schema.json), [ailig/schemas/provenance-memory-receipt-0.4.schema.json](../ailig/schemas/provenance-memory-receipt-0.4.schema.json), [ailig/schemas/provenance-memory-state-0.4.schema.json](../ailig/schemas/provenance-memory-state-0.4.schema.json), [ailig/schemas/provenance-memory-trace-0.4.schema.json](../ailig/schemas/provenance-memory-trace-0.4.schema.json), [ailig/schemas/structured-memory-execution-receipt-0.4.schema.json](../ailig/schemas/structured-memory-execution-receipt-0.4.schema.json), [ailig/schemas/structured-memory-function-body-0.4.schema.json](../ailig/schemas/structured-memory-function-body-0.4.schema.json), [ailig/schemas/structured-memory-module-0.4.schema.json](../ailig/schemas/structured-memory-module-0.4.schema.json), [ailig/schemas/structured-memory-program-0.4.schema.json](../ailig/schemas/structured-memory-program-0.4.schema.json), [ailig/spec/G_MEMORY_0_4.md](../ailig/spec/G_MEMORY_0_4.md), [ailig/spec/LANGUAGE_TYPE_REGISTRY_0_3.json](../ailig/spec/LANGUAGE_TYPE_REGISTRY_0_3.json), [ailig/spec/MEMORY_EXECUTION_0_4.md](../ailig/spec/MEMORY_EXECUTION_0_4.md), [ailig/spec/MEMORY_MODEL_0_3.md](../ailig/spec/MEMORY_MODEL_0_3.md), [ailig/spec/PHYSICAL_LAYOUT_0_4.md](../ailig/spec/PHYSICAL_LAYOUT_0_4.md), [ailig/spec/PROVENANCE_MEMORY_0_4.md](../ailig/spec/PROVENANCE_MEMORY_0_4.md), [ailig/spec/TYPE_SYSTEM_0_2.md](../ailig/spec/TYPE_SYSTEM_0_2.md)

## unsafe-descriptors

Explicit unsafe and target-bound memory descriptors

Limite: Validation of unsafe operation declarations, raw loans and physical layout boundaries is implemented; registry raw-cast/volatile/pointer names are not real hardware execution.

Próximo: Version executable unsafe transitions, check provenance/escape and reject unsupported target operations.

Backend nativo AILIG: `absent`.

- source: ausente/não aplicável (ver limite)
- cir: [ailig/memory_model_0_3.py](../ailig/memory_model_0_3.py)
- python: [ailig/memory_model_0_3.py](../ailig/memory_model_0_3.py)
- rust: [ailig/validator-rs/src/memory_model_0_3.rs](../ailig/validator-rs/src/memory_model_0_3.rs)
- tests: [ailig/tests/test_memory_model_0_3.py](../ailig/tests/test_memory_model_0_3.py)
- contracts: [ailig/spec/MEMORY_MODEL_0_3.md](../ailig/spec/MEMORY_MODEL_0_3.md), [ailig/spec/OPERATION_REGISTRY_0_3.json](../ailig/spec/OPERATION_REGISTRY_0_3.json)

## Escopo de documentos históricos

- [ailig/spec/AILIG_0_1.md](../ailig/spec/AILIG_0_1.md): Bootstrap 0.1 only; registry 0.3 supersedes the earlier operation registry.
- [ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md](../ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md): Unchecked aggregate gates may contain implemented slices; they are not an absence inventory.
- [ailig/spec/ALGEBRAIC_VALUE_SEMANTICS_0_3.md](../ailig/spec/ALGEBRAIC_VALUE_SEMANTICS_0_3.md): Earlier promotion notes; consult current shared profile freeze for admitted constructors/operations.
- [ailig/spec/RESULT_SEMANTICS_0_3.md](../ailig/spec/RESULT_SEMANTICS_0_3.md): Current shared freeze includes Result; exceptions/panic policy for systems remains separate.
- [ailig/spec/STRUCTURED_CONTROL_FLOW_0_3.md](../ailig/spec/STRUCTURED_CONTROL_FLOW_0_3.md): Acyclic core; separate bounded loop plans 0.4 also exist.
- [ailig/spec/TYPED_FUNCTION_BODY_0_3.md](../ailig/spec/TYPED_FUNCTION_BODY_0_3.md): Initial bounded body contract, not the complete current structured opcode surface.
- [ailig/spec/TYPE_SYSTEM_0_2.md](../ailig/spec/TYPE_SYSTEM_0_2.md): Versioned design; integration-pending statements do not describe every later executable layer.
- [docs/history/AILIG_RESEARCH_AND_ROADMAP_BEFORE_2026_11_01.md](../docs/history/AILIG_RESEARCH_AND_ROADMAP_BEFORE_2026_11_01.md): Historical roadmap, not active delivery obligations.

## Revalidação

```text
python -m ailig.normative_matrix_0_1 --check
python -m ailig.language_inventory_0_1 --check
```

JSON completo com hashes, operações e tipos: [inventário](../ailig/evidence/language_inventory_0_1.json).

# ADR 0007 — Layered CI execution evidence

Status: implemented and promoted by PR #65.

## Context

AILIG promotion is intentionally fail-closed. A required shard that does not
produce its evidence artifact must keep the promotion gate red.

GitHub Actions incidents exposed an observability boundary: some jobs can fail
before repository checkout or before any AILIG/Python/Rust code executes. In that
state the audited program cannot truthfully emit evidence about its own
non-execution.

A red GitHub job is therefore not, by itself, semantic evidence. CI must
distinguish failure before AILIG starts from failure produced by AILIG without
weakening promotion.

## Decision

AILIG CI uses a two-layer execution-evidence model.

### Layer 1 — internal AILIG evidence

Every required Python conformance shard that starts audited execution emits a
deterministic, canonical-hash-bound internal envelope.

The envelope binds at least:

- repository;
- exact commit SHA;
- workflow name, run id and run attempt;
- exact job name and shard id;
- attempt-scoped expected artifact;
- execution result;
- SHA-256 of the semantic shard artifact;
- AILIG-owned failure classification when applicable.

Internal evidence is final with respect to the AILIG-owned result, but may be
emitted while the surrounding GitHub job is still `in_progress`. It does not
claim that GitHub itself has completed the job.

### Layer 2 — external execution evidence

A separate job outside the audited shard matrix queries the GitHub Actions API for
the exact workflow run and run attempt.

It records:

- workflow aggregate status;
- child-job status;
- job id/name;
- whether the audited AILIG step started;
- whether required semantic evidence exists;
- failure layer/reason;
- exact repository/SHA/run/attempt/shard/artifact identity.

The collector can therefore classify the case where a runner never starts.

## Failure layers

Execution evidence distinguishes:

- `control-plane`;
- `runner-provisioning`;
- `toolchain-setup`;
- `ailig-runtime`;
- `ailig-semantic`;
- `evidence-aggregation`.

Infrastructure and semantic failures do not collapse into the same class.

## Fail-closed invariant

This ADR creates no green-by-infrastructure rule.

If required internal evidence is missing or invalid:

- promotion remains red;
- Layer 2 may explain why Layer 1 is absent;
- external evidence never substitutes for semantic evidence;
- infrastructure classification is diagnostic, not a waiver.

Aggregation rejects missing, duplicate, malformed, mismatched, wrong-head,
wrong-attempt and wrong-artifact evidence.

## Exact identity join

External and internal evidence join on:

- repository;
- exact commit SHA;
- workflow;
- workflow run id;
- run attempt;
- job name;
- shard id;
- expected artifact.

A numeric GitHub job id remains external diagnostic metadata and is not required
inside Layer 1.

## Artifact and rerun isolation

Promotion evidence is attempt-scoped both logically and physically.

Artifact names include `github.run_attempt`, including:

- frozen Python inventory;
- Rust parity binaries;
- semantic Python shard evidence;
- internal execution envelopes;
- internal aggregate gates;
- external evidence;
- external/internal pair reports;
- layered aggregate gates.

The semantic `expected_artifact` identity also includes the attempt.

Therefore:

- attempt 2 cannot silently consume attempt 1 shard evidence;
- stale-attempt internal evidence fails the exact identity join;
- mixing shards from different attempts fails closed;
- a partial rerun may be useful diagnostically but is not promotable without a
  complete current-attempt evidence set.

## Implemented components

PR #65 added:

- `ailig/ci/schemas/execution-evidence-0.1.schema.json`;
- `ailig/ci_execution_evidence_0_1.py`;
- `ailig/ci_github_execution_collector_0_1.py`;
- `ailig/ci_github_execution_gate_0_1.py`;
- internal shard evidence in `ailig/conformance_shard.py`;
- workflow wiring in `.github/workflows/ailig-conformance.yml`;
- positive and negative tests in
  `ailig/tests/test_reproducible_build_gate.py`;
- operational contract documentation in
  `ailig/ci/CI_EXECUTION_EVIDENCE_0_1.md`.

## Promotion evidence

PR #65 audited exact head:

`8fd1ec26c87ff3781d88dcfd8dd6268a3c8e13e9`

All five required exact-head workflows succeeded:

- AILIG conformance: `38142345941`;
- AILIG reproducible Rust build: `38142345926`;
- AILIG CIR structural canonical round-trip: `38142345912`;
- AILIG CIR structural differential fuzz: `38142345918`;
- AILIG CIR 10k differential fuzz: `38142345962`.

The conformance run published a complete attempt-1 set for both Ubuntu and
Windows: 16 semantic shard artifacts, 16 internal envelopes, inventory, Rust
parity binaries, semantic/internal aggregate gates, external evidence, pair
reports and layered gate.

PR #65 merge commit:

`21522ab56b0536ab154b77cbba188544f760e35b`

## Consequences

AILIG promotion remains conservative while failures become independently
auditable. A missing shard can be classified as execution never started,
toolchain/setup, runtime, semantic or aggregation failure without weakening the
requirement for complete semantic evidence.

GitHub Actions status remains an orchestration signal. Exact-head structured
evidence and fail-closed aggregation remain the promotion authority.

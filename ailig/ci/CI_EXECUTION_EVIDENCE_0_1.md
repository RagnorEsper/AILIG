# AILIG CI Execution Evidence 0.1

Status: CI/audit hardening contract implementing the first slice of ADR 0007.
This document is operational CI authority, not language-semantic authority.

## Purpose

Represent execution observability independently from semantic evidence so that:

- a job that never starts can be classified without pretending semantic success;
- a job that starts can bind external GitHub state to internal AILIG evidence;
- workflow aggregate state and child-job state remain separate;
- required evidence remains fail-closed.

## Layers

### External

Source: `github-api`.

External evidence may observe control-plane state even when no runner starts.
It records both `workflow_status` and `job_status` because GitHub can report a
workflow as `queued` while child jobs are already running or completed.

### Internal

Source: `ailig-job`.

Internal evidence exists only after AILIG-owned execution starts. It must be final,
present and hash-bound with respect to the AILIG-owned result. It may be emitted
while the surrounding GitHub job is still `in_progress`; only Layer 2 can later
prove that the GitHub job itself completed. Internal failures are classified as:

- `ailig-runtime`;
- `ailig-semantic`;
- `evidence-aggregation`.

## Identity

External and internal evidence join on:

- repository;
- exact commit SHA;
- workflow;
- workflow run id;
- run attempt;
- attempt-scoped expected artifact name;
- job name;
- shard id;
- expected artifact.

A numeric GitHub job id is diagnostic metadata, not part of the cross-layer
identity because it is not reliably available inside the running job.

## Fail-closed pair rule

One required pair passes only when:

- external and internal identities match exactly;
- both layers report execution started;
- both layers report the required evidence present;
- both outcomes are `success`.

An infrastructure classification explains missing internal evidence but never
waives it.

A wrong-head or otherwise mismatched pair is an
`evidence-aggregation` failure.

## Determinism

`source_timestamp` is supplied from an authoritative source; builders never read
the local clock.

Every envelope is canonical-hash bound through `envelope_sha256`.

## Internal conformance-shard evidence

`ailig.conformance_shard run` can now optionally emit Layer 1 internal evidence.

The two optional arguments are paired:

- `--internal-context-file <json>`;
- `--internal-evidence-output <json>`.

The context is explicit and versioned as
`ailig.ci-conformance-internal-context/0.1`. It supplies the stable GitHub/run
identity and source timestamp; the shard itself does not read the local clock.
When generated inside the running shard job, `job_status` is honestly recorded as
`in_progress`. A later external observation supplies final GitHub job state.

After the deterministic shard evidence JSON is finalized, the shard hashes the
exact artifact bytes and binds that SHA-256 into the internal execution envelope.

Classification is deterministic:

- completed successful shard -> `success`;
- unittest assertion failures -> `ailig-semantic`;
- unittest errors/exceptions -> `ailig-runtime`.

Incomplete shard evidence cannot emit an internal envelope.

The Python conformance matrix now supplies this context explicitly before the
audited shard step. Each shard writes:

- the existing semantic shard artifact
  `ailig-python-conformance-attempt-<attempt>-<platform>-<shard>`;
- a separate internal execution envelope artifact
  `ailig-python-execution-evidence-attempt-<attempt>-<platform>-<shard>`.

The internal envelope is mandatory at upload time. If it is absent, artifact
publication fails and the job remains red.

Each platform gate also downloads the full internal-envelope set and requires
exactly one envelope for every shard index. The gate validates:

- canonical envelope hash;
- internal layer/source;
- repository and exact commit SHA;
- workflow id/name, run id and attempt;
- exact job name, shard id and expected artifact name;
- successful AILIG-owned outcome;
- one-to-one shard coverage without duplicates;
- `evidence_artifact_sha256` against the exact bytes of the downloaded semantic
  shard artifact.

Missing, duplicate, wrong-head, mismatched-identity or wrong-artifact evidence is
therefore fail-closed before the platform conformance gate can succeed.

## Live Layer 2 + join gate

The workflow now runs a separate `python-layered-evidence-gate` job after the
Python shard matrix, with `if: always()` and `actions: read`.

This job is outside the audited shard jobs. It queries the exact GitHub workflow
run and run-attempt job list, then creates one external envelope per expected
Python shard. It separately downloads any semantic/internal artifacts that exist.

For each shard it writes:

- Layer 2 external execution evidence;
- an external/internal pair report;
- a per-platform aggregate layered gate.

If a shard never receives a runner, the external collector can record
`runner-provisioning` even though Layer 1 is absent. The pair remains red.
Missing jobs are classified as control-plane failures. Wrong-head internal
evidence becomes an evidence-aggregation failure.

The final `conformance gate` now requires this layered gate in addition to the
existing semantic platform gate. Therefore external diagnostics explain failure
location but never waive missing semantic evidence.

## GitHub collector adapter

`ailig/ci_github_execution_collector_0_1.py` converts a GitHub workflow-run
payload plus one job payload into external evidence.

The caller supplies the exact AILIG-owned step name(s) that prove audited
execution started. Checkout/setup/toolchain steps do not count as AILIG execution.

Classification is conservative:

- completed failure with no runner/steps -> `runner-provisioning`;
- setup/toolchain failure before the audited step -> `toolchain-setup`;
- audited step started and the job failed -> provisional `ailig-runtime`,
  refined by internal evidence when available;
- successful job without the required artifact -> `evidence-aggregation`;
- non-final/not-started observations remain non-success.

Schema:

`ailig/ci/schemas/execution-evidence-0.1.schema.json`


## Rerun / attempt isolation

Promotion evidence is attempt-scoped both logically and physically.

The Python inventory, Rust parity binaries, semantic shard artifacts, internal
envelopes and aggregate gate artifacts include `github.run_attempt` in their
artifact names. The internal/external identity also binds `run_attempt`, and the
semantic `expected_artifact` name contains that attempt.

Consequences:

- an attempt 2 gate cannot silently consume an attempt 1 semantic/internal artifact;
- an internal envelope from another attempt fails the exact identity join;
- mixing shards from different attempts fails closed;
- a partial "re-run failed jobs" may be useful diagnostically but is not
  promotable if it cannot produce the complete current-attempt evidence set;
- promotion after a failed attempt requires a complete new attempt with a complete
  current-attempt evidence set.

This deliberately favors exact auditability over reuse of stale successful
artifacts from an earlier attempt.

"""GitHub API adapter for AILIG layered CI execution evidence 0.1."""

from __future__ import annotations

from typing import Any, Iterable

from ailig.ci_execution_evidence_0_1 import build_execution_evidence_0_1
from ailig.validator import ValidationError


_ACTIVE_STEP_STATUSES = {"in_progress", "completed"}


def _status(value: Any) -> str:
    if value in {
        "queued",
        "in_progress",
        "completed",
        "waiting",
        "pending",
        "requested",
    }:
        return value
    return "unknown"


def _timestamp(run: dict[str, Any], job: dict[str, Any]) -> str:
    for value in (
        job.get("completed_at"),
        job.get("started_at"),
        run.get("updated_at"),
        run.get("created_at"),
    ):
        if isinstance(value, str) and value:
            return value
    raise ValidationError("$", "GitHub run/job payload has no stable source timestamp")


def _steps(job: dict[str, Any]) -> list[dict[str, Any]]:
    value = job.get("steps", [])
    if not isinstance(value, list):
        raise ValidationError("$.job.steps", "must be an array")
    if any(not isinstance(item, dict) for item in value):
        raise ValidationError("$.job.steps", "must contain objects")
    return value


def collect_github_job_execution_evidence_0_1(
    run: dict[str, Any],
    job: dict[str, Any],
    *,
    expected_artifact: str,
    execution_step_names: Iterable[str],
    shard_id: str | None = None,
    evidence_artifact_sha256: str | None = None,
) -> dict[str, Any]:
    """Convert GitHub run/job state into deterministic external evidence.

    execution_step_names names the AILIG-owned step(s) whose start proves that
    audited execution began. Setup/checkout/toolchain steps do not count.
    """

    if not isinstance(run, dict) or not isinstance(job, dict):
        raise ValidationError("$", "run and job must be objects")
    names = tuple(execution_step_names)
    if not names or any(not isinstance(name, str) or not name for name in names):
        raise ValidationError("$.execution_step_names", "must contain named audited steps")
    if len(names) != len(set(names)):
        raise ValidationError("$.execution_step_names", "must be unique")

    steps = _steps(job)
    audited = [step for step in steps if step.get("name") in names]
    execution_started = any(
        _status(step.get("status")) in _ACTIVE_STEP_STATUSES for step in audited
    )
    evidence_present = evidence_artifact_sha256 is not None

    workflow_status = _status(run.get("status"))
    job_status = _status(job.get("status"))
    job_conclusion = job.get("conclusion")

    failure_layer: str | None
    failure_reason: str | None
    outcome: str

    if job_conclusion == "success" and execution_started and evidence_present:
        outcome = "success"
        failure_layer = None
        failure_reason = None
    elif job_conclusion == "failure" and execution_started:
        outcome = "failure"
        failure_layer = "ailig-runtime"
        failure_reason = "audited execution started and GitHub job concluded failure"
    elif job_conclusion == "failure" and not execution_started:
        outcome = "not-run"
        if not steps or not job.get("started_at"):
            failure_layer = "runner-provisioning"
            failure_reason = "GitHub job failed before a runner/audited step started"
        else:
            failure_layer = "toolchain-setup"
            failure_reason = "GitHub job failed before the audited AILIG execution step"
    elif job_conclusion == "success" and execution_started and not evidence_present:
        outcome = "unknown"
        failure_layer = "evidence-aggregation"
        failure_reason = "GitHub job succeeded but required evidence artifact is absent"
    elif execution_started:
        outcome = "unknown"
        failure_layer = "ailig-runtime"
        failure_reason = "audited AILIG execution has started but is not final"
    else:
        outcome = "unknown"
        failure_layer = "control-plane"
        failure_reason = "audited AILIG execution has not started at observation time"

    repository = run.get("repository", {}).get("full_name")
    if not isinstance(repository, str) or not repository:
        repository = run.get("repository_full_name")
    if not isinstance(repository, str) or not repository:
        raise ValidationError("$.run.repository", "missing repository full name")

    workflow = run.get("name")
    if not isinstance(workflow, str) or not workflow:
        raise ValidationError("$.run.name", "missing workflow name")

    return build_execution_evidence_0_1(
        layer="external",
        source="github-api",
        repository=repository,
        commit_sha=run.get("head_sha"),
        workflow=workflow,
        workflow_run_id=run.get("id"),
        run_attempt=run.get("run_attempt"),
        workflow_status=workflow_status,
        job_id=job.get("id"),
        job_name=job.get("name"),
        job_status=job_status,
        shard_id=shard_id,
        expected_artifact=expected_artifact,
        execution_started=execution_started,
        evidence_present=evidence_present,
        outcome=outcome,
        failure_layer=failure_layer,
        failure_reason=failure_reason,
        source_timestamp=_timestamp(run, job),
        evidence_artifact_sha256=evidence_artifact_sha256,
    )

"""Deterministic layered CI execution evidence for ADR 0007."""

from __future__ import annotations

import re
from typing import Any

from ailig.validator import ValidationError, canonical_hash

SCHEMA = "ailig.ci-execution-evidence/0.1"
PAIR_SCHEMA = "ailig.ci-execution-evidence-pair/0.1"
LAYERS = {"external", "internal"}
SOURCES = {"github-api", "ailig-job"}
STATUSES = {"queued", "in_progress", "completed", "waiting", "pending", "requested", "unknown"}
OUTCOMES = {"success", "failure", "not-run", "unknown"}
FAILURE_LAYERS = {
    "control-plane",
    "runner-provisioning",
    "toolchain-setup",
    "ailig-runtime",
    "ailig-semantic",
    "evidence-aggregation",
}
INTERNAL_FAILURE_LAYERS = {"ailig-runtime", "ailig-semantic", "evidence-aggregation"}
PRESTART_FAILURE_LAYERS = {"control-plane", "runner-provisioning", "toolchain-setup"}
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
TIMESTAMP_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)

_REQUIRED_KEYS = {
    "schema",
    "layer",
    "source",
    "repository",
    "commit_sha",
    "workflow",
    "workflow_run_id",
    "run_attempt",
    "workflow_status",
    "job_id",
    "job_name",
    "job_status",
    "shard_id",
    "expected_artifact",
    "execution_started",
    "evidence_present",
    "outcome",
    "failure_layer",
    "failure_reason",
    "source_timestamp",
    "evidence_artifact_sha256",
    "envelope_sha256",
}


def _string(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValidationError(path, "must be a non-empty string")
    return value


def _positive_integer(value: Any, path: str, *, nullable: bool = False) -> int | None:
    if value is None and nullable:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValidationError(path, "must be a positive integer")
    return value


def _nullable_string(value: Any, path: str) -> str | None:
    if value is None:
        return None
    return _string(value, path)


def evidence_identity_0_1(value: dict[str, Any]) -> dict[str, Any]:
    """Return the exact identity shared by external and internal evidence."""

    return {
        "repository": value["repository"],
        "commit_sha": value["commit_sha"],
        "workflow": value["workflow"],
        "workflow_run_id": value["workflow_run_id"],
        "run_attempt": value["run_attempt"],
        "job_name": value["job_name"],
        "shard_id": value["shard_id"],
        "expected_artifact": value["expected_artifact"],
    }


def validate_execution_evidence_0_1(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValidationError("$", "execution evidence must be an object")
    if set(value) != _REQUIRED_KEYS:
        missing = _REQUIRED_KEYS - set(value)
        unknown = set(value) - _REQUIRED_KEYS
        if missing:
            raise ValidationError("$", "missing keys: " + ", ".join(sorted(missing)))
        raise ValidationError("$", "unknown keys: " + ", ".join(sorted(unknown)))

    if value["schema"] != SCHEMA:
        raise ValidationError("$.schema", "unsupported execution evidence schema")
    if value["layer"] not in LAYERS:
        raise ValidationError("$.layer", "unsupported evidence layer")
    if value["source"] not in SOURCES:
        raise ValidationError("$.source", "unsupported evidence source")
    if value["layer"] == "external" and value["source"] != "github-api":
        raise ValidationError("$.source", "external evidence must come from github-api")
    if value["layer"] == "internal" and value["source"] != "ailig-job":
        raise ValidationError("$.source", "internal evidence must come from ailig-job")

    _string(value["repository"], "$.repository")
    commit_sha = _string(value["commit_sha"], "$.commit_sha")
    if SHA40_RE.fullmatch(commit_sha) is None:
        raise ValidationError("$.commit_sha", "must be a lowercase 40-hex commit SHA")
    _string(value["workflow"], "$.workflow")
    _positive_integer(value["workflow_run_id"], "$.workflow_run_id")
    _positive_integer(value["run_attempt"], "$.run_attempt")
    _positive_integer(value["job_id"], "$.job_id", nullable=True)
    _string(value["job_name"], "$.job_name")
    _nullable_string(value["shard_id"], "$.shard_id")
    _string(value["expected_artifact"], "$.expected_artifact")

    for key in ("workflow_status", "job_status"):
        if value[key] not in STATUSES:
            raise ValidationError(f"$.{key}", "unsupported execution status")
    if value["outcome"] not in OUTCOMES:
        raise ValidationError("$.outcome", "unsupported execution outcome")

    if not isinstance(value["execution_started"], bool):
        raise ValidationError("$.execution_started", "must be a boolean")
    if not isinstance(value["evidence_present"], bool):
        raise ValidationError("$.evidence_present", "must be a boolean")

    failure_layer = value["failure_layer"]
    failure_reason = value["failure_reason"]
    if failure_layer is not None and failure_layer not in FAILURE_LAYERS:
        raise ValidationError("$.failure_layer", "unsupported failure layer")
    _nullable_string(failure_reason, "$.failure_reason")

    timestamp = _string(value["source_timestamp"], "$.source_timestamp")
    if TIMESTAMP_RE.fullmatch(timestamp) is None:
        raise ValidationError("$.source_timestamp", "must be an RFC3339 timestamp")

    evidence_sha = value["evidence_artifact_sha256"]
    if evidence_sha is not None:
        if not isinstance(evidence_sha, str) or SHA256_RE.fullmatch(evidence_sha) is None:
            raise ValidationError(
                "$.evidence_artifact_sha256", "must be null or a lowercase SHA-256"
            )
    envelope_sha = value["envelope_sha256"]
    if not isinstance(envelope_sha, str) or SHA256_RE.fullmatch(envelope_sha) is None:
        raise ValidationError("$.envelope_sha256", "must be a lowercase SHA-256")

    if value["evidence_present"] != (evidence_sha is not None):
        raise ValidationError(
            "$.evidence_present",
            "must exactly match presence of evidence_artifact_sha256",
        )

    if value["layer"] == "internal":
        if not value["execution_started"]:
            raise ValidationError("$.execution_started", "internal evidence requires execution")
        if not value["evidence_present"]:
            raise ValidationError("$.evidence_present", "internal evidence must be present")
        if value["outcome"] not in {"success", "failure"}:
            raise ValidationError("$.outcome", "internal evidence must be final")
        if value["job_status"] not in {"in_progress", "completed"}:
            raise ValidationError(
                "$.job_status",
                "internal evidence requires an active or completed GitHub job",
            )
        if failure_layer is not None and failure_layer not in INTERNAL_FAILURE_LAYERS:
            raise ValidationError(
                "$.failure_layer", "internal failure classification is not AILIG-owned"
            )

    if not value["execution_started"]:
        if value["layer"] != "external":
            raise ValidationError("$.layer", "pre-start evidence must be external")
        if value["evidence_present"]:
            raise ValidationError("$.evidence_present", "pre-start evidence cannot exist")
        if value["outcome"] not in {"not-run", "unknown"}:
            raise ValidationError("$.outcome", "pre-start outcome must be not-run or unknown")
        if failure_layer not in PRESTART_FAILURE_LAYERS:
            raise ValidationError(
                "$.failure_layer", "pre-start failure must be control-plane, runner-provisioning or toolchain-setup"
            )

    if value["outcome"] == "success":
        if not value["execution_started"] or not value["evidence_present"]:
            raise ValidationError("$", "successful evidence must have executed and be present")
        if value["layer"] == "external" and value["job_status"] != "completed":
            raise ValidationError(
                "$.job_status", "successful external evidence requires a completed job"
            )
        if failure_layer is not None or failure_reason is not None:
            raise ValidationError("$", "successful evidence cannot carry a failure")
    elif value["outcome"] == "failure":
        if not value["execution_started"]:
            raise ValidationError("$.outcome", "pre-start failures use not-run")
        if failure_layer is None or failure_reason is None:
            raise ValidationError("$", "failed execution requires layer and reason")
    elif value["outcome"] in {"not-run", "unknown"}:
        if failure_layer is None or failure_reason is None:
            raise ValidationError("$", "non-success outcome requires layer and reason")

    unsigned = {key: member for key, member in value.items() if key != "envelope_sha256"}
    if value["envelope_sha256"] != canonical_hash(unsigned):
        raise ValidationError("$.envelope_sha256", "execution evidence canonical hash mismatch")
    return value


def build_execution_evidence_0_1(**members: Any) -> dict[str, Any]:
    if "envelope_sha256" in members:
        raise ValidationError("$.envelope_sha256", "is computed, not supplied")
    value = {"schema": SCHEMA, **members}
    value["envelope_sha256"] = canonical_hash(value)
    return validate_execution_evidence_0_1(value)


def evaluate_required_pair_0_1(
    external: Any,
    internal: Any | None,
) -> dict[str, Any]:
    """Join one required external/internal identity and fail closed."""

    external_value = validate_execution_evidence_0_1(external)
    if external_value["layer"] != "external":
        raise ValidationError("$.external", "expected external execution evidence")

    internal_value = None
    identity_match = False
    if internal is not None:
        internal_value = validate_execution_evidence_0_1(internal)
        if internal_value["layer"] != "internal":
            raise ValidationError("$.internal", "expected internal execution evidence")
        identity_match = evidence_identity_0_1(external_value) == evidence_identity_0_1(
            internal_value
        )

    passed = bool(
        internal_value is not None
        and identity_match
        and external_value["execution_started"]
        and external_value["evidence_present"]
        and external_value["outcome"] == "success"
        and internal_value["execution_started"]
        and internal_value["evidence_present"]
        and internal_value["outcome"] == "success"
    )

    if passed:
        failure_layer = None
        failure_reason = None
    elif not identity_match and internal_value is not None:
        failure_layer = "evidence-aggregation"
        failure_reason = "external/internal evidence identity mismatch"
    elif internal_value is None:
        failure_layer = external_value["failure_layer"] or "evidence-aggregation"
        failure_reason = (
            external_value["failure_reason"]
            or "required internal semantic evidence is missing"
        )
    elif internal_value["outcome"] == "failure":
        failure_layer = internal_value["failure_layer"]
        failure_reason = internal_value["failure_reason"]
    else:
        failure_layer = external_value["failure_layer"] or "evidence-aggregation"
        failure_reason = external_value["failure_reason"] or "required evidence did not pass"

    identity = evidence_identity_0_1(external_value)
    report = {
        "schema": PAIR_SCHEMA,
        "identity": identity,
        "identity_sha256": canonical_hash(identity),
        "external_envelope_sha256": external_value["envelope_sha256"],
        "internal_envelope_sha256": (
            None if internal_value is None else internal_value["envelope_sha256"]
        ),
        "identity_match": identity_match,
        "passed": passed,
        "failure_layer": failure_layer,
        "failure_reason": failure_reason,
    }
    return report

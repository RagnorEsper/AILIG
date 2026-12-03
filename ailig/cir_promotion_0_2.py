"""Deterministic readiness gate for promoting CIR 0.2."""

from __future__ import annotations

from typing import Any

from ailig.validator import ValidationError, canonical_hash


BOOLEAN_GATES = (
    "canonical_parity",
    "diagnostic_parity",
    "dual_bundle_parity",
    "execution_result_parity",
    "full_python_suite",
    "full_rust_suite",
    "tamper_rejection",
    "trace_parity",
)
MINIMUM_SEMANTIC_CASES = 100
MINIMUM_SEEDED_CASES = 1_000


def _blockers(observations: dict[str, Any]) -> list[str]:
    blockers = [
        f"gate.{name}"
        for name in BOOLEAN_GATES
        if observations.get(name) is not True
    ]
    if observations.get("semantic_cases", -1) < MINIMUM_SEMANTIC_CASES:
        blockers.append("coverage.semantic_cases")
    if observations.get("seeded_cases", -1) < MINIMUM_SEEDED_CASES:
        blockers.append("coverage.seeded_cases")
    if observations.get("open_blockers"):
        blockers.append("project.open_blockers")
    return sorted(blockers)


def build_cir_promotion_evaluation(observations: dict[str, Any]) -> dict[str, Any]:
    required = {*BOOLEAN_GATES, "semantic_cases", "seeded_cases", "open_blockers"}
    if set(observations) != required:
        raise ValidationError("$.observations", "promotion observations do not match policy")
    if (
        any(not isinstance(observations[name], bool) for name in BOOLEAN_GATES)
        or not isinstance(observations["semantic_cases"], int)
        or isinstance(observations["semantic_cases"], bool)
        or observations["semantic_cases"] < 0
        or not isinstance(observations["seeded_cases"], int)
        or isinstance(observations["seeded_cases"], bool)
        or observations["seeded_cases"] < 0
        or not isinstance(observations["open_blockers"], list)
        or any(not isinstance(item, str) or not item for item in observations["open_blockers"])
        or observations["open_blockers"] != sorted(set(observations["open_blockers"]))
    ):
        raise ValidationError("$.observations", "invalid promotion observation value")
    blockers = _blockers(observations)
    unsigned = {
        "schema": "ailig.cir-promotion-evaluation/0.2",
        "candidate": "cir-0.2",
        "compatibility": "cir-0.1",
        "policy": {
            "minimum_semantic_cases": MINIMUM_SEMANTIC_CASES,
            "minimum_seeded_cases": MINIMUM_SEEDED_CASES,
            "required_boolean_gates": list(BOOLEAN_GATES),
            "require_zero_open_blockers": True,
        },
        "observations": observations,
        "decision": "ready" if not blockers else "blocked",
        "blockers": blockers,
        "read_only": True,
    }
    return {**unsigned, "evaluation_sha256": canonical_hash(unsigned)}


def validate_cir_promotion_evaluation(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema",
        "candidate",
        "compatibility",
        "policy",
        "observations",
        "decision",
        "blockers",
        "read_only",
        "evaluation_sha256",
    }:
        raise ValidationError("$", "invalid CIR promotion evaluation members")
    rebuilt = build_cir_promotion_evaluation(value["observations"])
    if value != rebuilt:
        raise ValidationError("$", "CIR promotion evaluation mismatch")
    return value

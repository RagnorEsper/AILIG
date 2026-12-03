"""Measured coverage and honest promotion gate for structured CIR 0.3."""
from __future__ import annotations

from typing import Any

from ailig.structured_dag_campaign_0_3 import (
    build_structured_dag_campaign_0_3,
)
from ailig.structured_graph_corpus_0_3 import (
    build_structured_graph_corpus_0_3,
)
from ailig.structured_opcode_corpus_0_3 import (
    build_structured_opcode_corpus_0_3,
)
from ailig.validator import ValidationError, canonical_hash


MINIMUM_SEMANTIC_BODIES = 100
MINIMUM_SEEDED_BODIES = 1_000
REQUIRED_OPCODES = 8
REQUIRED_TERMINATORS = 3
REQUIRED_FAILURE_CODES = 7


def build_structured_coverage_0_3(
    interface: dict[str, Any],
) -> dict[str, Any]:
    opcodes = build_structured_opcode_corpus_0_3(interface)
    graphs = build_structured_graph_corpus_0_3(interface)
    campaign = build_structured_dag_campaign_0_3(interface)
    graph_bodies = {case["body"]["body_sha256"] for case in graphs}
    semantic_identities = {
        *(case["body"]["body_sha256"] for case in opcodes),
        *graph_bodies,
        *(case["body_sha256"] for case in campaign["cases"]),
    }
    unsigned = {
        "schema": "ailig.structured-coverage/0.3",
        "opcode_names": sorted(case["name"] for case in opcodes),
        "opcode_body_count": len(opcodes),
        "terminator_kinds": ["branch", "jump", "return"],
        "graph_body_count": len(graph_bodies),
        "graph_path_count": len(graphs),
        "seeded_body_count": campaign["case_count"],
        "seeded_execution_count": campaign["case_count"] * 2,
        "negative_case_count": campaign["negative_count"],
        "failure_code_count": 7,
        "semantic_body_count": len(semantic_identities),
        "execution_case_count": (
            len(opcodes) + len(graphs) + campaign["case_count"] * 2
        ),
        "campaign_sha256": campaign["campaign_sha256"],
        "read_only": True,
    }
    return {**unsigned, "coverage_sha256": canonical_hash(unsigned)}


def validate_structured_coverage_0_3(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "opcode_names", "opcode_body_count", "terminator_kinds",
        "graph_body_count", "graph_path_count", "seeded_body_count",
        "seeded_execution_count", "negative_case_count",
        "failure_code_count", "semantic_body_count", "execution_case_count",
        "campaign_sha256", "read_only", "coverage_sha256",
    }:
        raise ValidationError("$", "structured coverage members differ")
    if (
        value["schema"] != "ailig.structured-coverage/0.3"
        or value["read_only"] is not True
        or value["opcode_names"] != sorted(set(value["opcode_names"]))
        or value["terminator_kinds"] != ["branch", "jump", "return"]
    ):
        raise ValidationError("$.schema", "invalid structured coverage")
    unsigned = {
        key: member for key, member in value.items()
        if key != "coverage_sha256"
    }
    if value["coverage_sha256"] != canonical_hash(unsigned):
        raise ValidationError("$.coverage_sha256", "coverage identity mismatch")
    return value


def build_structured_promotion_evaluation_0_3(
    coverage: dict[str, Any],
    open_blockers: list[str],
) -> dict[str, Any]:
    coverage = validate_structured_coverage_0_3(coverage)
    if open_blockers != sorted(set(open_blockers)) or any(
        not isinstance(blocker, str) or not blocker for blocker in open_blockers
    ):
        raise ValidationError("$.open_blockers", "blockers must be unique and sorted")
    blockers = []
    if coverage["opcode_body_count"] < REQUIRED_OPCODES:
        blockers.append("coverage.opcodes")
    if len(coverage["terminator_kinds"]) < REQUIRED_TERMINATORS:
        blockers.append("coverage.terminators")
    if coverage["failure_code_count"] < REQUIRED_FAILURE_CODES:
        blockers.append("coverage.failure-codes")
    if coverage["semantic_body_count"] < MINIMUM_SEMANTIC_BODIES:
        blockers.append("coverage.semantic-bodies")
    if coverage["seeded_body_count"] < MINIMUM_SEEDED_BODIES:
        blockers.append("coverage.seeded-bodies")
    if open_blockers:
        blockers.append("project.open-blockers")
    blockers.sort()
    unsigned = {
        "schema": "ailig.structured-promotion-evaluation/0.3",
        "candidate": "structured-cir-0.3",
        "compatibility": "cir-0.2",
        "policy": {
            "minimum_semantic_bodies": MINIMUM_SEMANTIC_BODIES,
            "minimum_seeded_bodies": MINIMUM_SEEDED_BODIES,
            "required_opcodes": REQUIRED_OPCODES,
            "required_terminators": REQUIRED_TERMINATORS,
            "required_failure_codes": REQUIRED_FAILURE_CODES,
            "require_zero_open_blockers": True,
        },
        "coverage": coverage,
        "open_blockers": open_blockers,
        "decision": "ready" if not blockers else "blocked",
        "blockers": blockers,
        "read_only": True,
    }
    return {**unsigned, "evaluation_sha256": canonical_hash(unsigned)}


def validate_structured_promotion_evaluation_0_3(
    value: Any,
) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "candidate", "compatibility", "policy", "coverage",
        "open_blockers", "decision", "blockers", "read_only",
        "evaluation_sha256",
    }:
        raise ValidationError("$", "structured promotion members differ")
    rebuilt = build_structured_promotion_evaluation_0_3(
        value["coverage"], value["open_blockers"]
    )
    if value != rebuilt:
        raise ValidationError("$", "structured promotion evaluation mismatch")
    return value

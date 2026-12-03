"""Content-addressed seeded DAG property campaign for AILIG 0.3."""
from __future__ import annotations

from typing import Any

from ailig.structured_execution_requirements_0_3 import (
    build_structured_execution_requirements_0_3,
)
from ailig.structured_executor_0_3 import (
    execute_structured_function_body_0_3,
)
from ailig.structured_seeded_dag_0_3 import (
    build_seeded_structured_dag_0_3,
    mutate_seeded_dag_invalid_0_3,
)
from ailig.validator import ValidationError, canonical_hash


DEFAULT_CAMPAIGN = tuple(
    (
        (index * 2_654_435_761 + 1_013_904_223) & 0xFFFFFFFF,
        3 + index,
    )
    for index in range(24)
)


def validate_structured_dag_campaign_0_3(
    value: Any,
) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "generator", "cases", "case_count", "negative_cases",
        "negative_count", "read_only", "campaign_sha256",
    }:
        raise ValidationError("$", "campaign members differ")
    if (
        value["schema"] != "ailig.structured-dag-campaign/0.3"
        or value["read_only"] is not True
        or value["generator"] != {
            "algorithm": "lcg32",
            "multiplier": 1_664_525,
            "increment": 1_013_904_223,
        }
        or not isinstance(value["cases"], list)
        or not isinstance(value["negative_cases"], list)
        or value["case_count"] != len(value["cases"])
        or value["negative_count"] != len(value["negative_cases"])
    ):
        raise ValidationError("$.schema", "invalid campaign contract")
    coordinates = [
        (case["seed"], case["node_count"]) for case in value["cases"]
    ]
    if coordinates != sorted(set(coordinates)):
        raise ValidationError("$.cases", "campaign coordinates must be unique and sorted")
    identities = [case["body_sha256"] for case in value["cases"]]
    if len(identities) != len(set(identities)):
        raise ValidationError("$.cases", "campaign bodies must be unique")
    if [case["kind"] for case in value["negative_cases"]] != [
        "cycle", "mistyped-edge", "unreachable"
    ]:
        raise ValidationError("$.negative_cases", "minimal failures differ")
    unsigned = {
        key: member for key, member in value.items()
        if key != "campaign_sha256"
    }
    if value["campaign_sha256"] != canonical_hash(unsigned):
        raise ValidationError("$.campaign_sha256", "campaign identity mismatch")
    return value


def build_structured_dag_campaign_0_3(
    interface: dict[str, Any],
    matrix: tuple[tuple[int, int], ...] = DEFAULT_CAMPAIGN,
) -> dict[str, Any]:
    primitives = {
        descriptor["type"]["name"]: descriptor["type_sha256"]
        for descriptor in interface["types"]
        if descriptor["type"]["kind"] == "primitive"
    }
    boolean = primitives["bool"]
    integer = primitives["i64"]
    cases = []
    for seed, node_count in sorted(matrix):
        body = build_seeded_structured_dag_0_3(
            interface, seed, node_count
        )
        receipts = []
        for condition in (False, True):
            arguments = [
                {"type_sha256": boolean, "value": condition},
                {"type_sha256": integer, "value": 10},
                {"type_sha256": integer, "value": 42},
            ]
            receipt = execute_structured_function_body_0_3(body, arguments)
            receipts.append(receipt["execution_sha256"])
        requirements = build_structured_execution_requirements_0_3(body)
        cases.append(
            {
                "seed": seed,
                "node_count": node_count,
                "body_sha256": body["body_sha256"],
                "false_execution_sha256": receipts[0],
                "true_execution_sha256": receipts[1],
                "requirements_sha256": requirements[
                    "requirements_sha256"
                ],
            }
        )
    minimal = build_seeded_structured_dag_0_3(interface, 0, 3)
    negative_cases = [
        {
            "kind": mutation["name"],
            "document_sha256": canonical_hash(mutation["body"]),
            "seed": 0,
            "node_count": 3,
        }
        for mutation in mutate_seeded_dag_invalid_0_3(minimal, boolean)
    ]
    negative_cases.sort(key=lambda case: case["kind"])
    unsigned = {
        "schema": "ailig.structured-dag-campaign/0.3",
        "generator": {
            "algorithm": "lcg32",
            "multiplier": 1_664_525,
            "increment": 1_013_904_223,
        },
        "cases": cases,
        "case_count": len(cases),
        "negative_cases": negative_cases,
        "negative_count": len(negative_cases),
        "read_only": True,
    }
    return validate_structured_dag_campaign_0_3(
        {**unsigned, "campaign_sha256": canonical_hash(unsigned)}
    )

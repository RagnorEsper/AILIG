"""Seeded, byte-reproducible DAG generation for AILIG 0.3 testing."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from ailig.structured_control_flow_0_3 import (
    build_structured_function_body_0_3,
)


class _Lcg:
    def __init__(self, seed: int):
        self.state = seed & 0xFFFFFFFF

    def next(self) -> int:
        self.state = (
            1_664_525 * self.state + 1_013_904_223
        ) & 0xFFFFFFFF
        return self.state


def build_seeded_structured_dag_0_3(
    interface: dict[str, Any],
    seed: int,
    node_count: int = 6,
) -> dict[str, Any]:
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 2**32:
        raise ValueError("seed must be u32")
    if not 3 <= node_count <= 32:
        raise ValueError("node_count must be between 3 and 32")
    primitives = {
        descriptor["type"]["name"]: descriptor["type_sha256"]
        for descriptor in interface["types"]
        if descriptor["type"]["kind"] == "primitive"
    }
    boolean = primitives["bool"]
    integer = primitives["i64"]
    generator = _Lcg(seed)

    def source(name: str, identity: str) -> dict[str, Any]:
        return {"source": name, "type_sha256": identity}

    node_names = [f"node{index:02d}" for index in range(node_count)]
    blocks: list[dict[str, Any]] = [
        {
            "name": "entry",
            "parameters": [
                {"name": "condition", "type_sha256": boolean},
                {"name": "no", "type_sha256": integer},
                {"name": "yes", "type_sha256": integer},
            ],
            "operations": [],
            "terminator": {
                "kind": "jump",
                "target": node_names[0],
                "arguments": [
                    source("param:condition", boolean),
                    source("param:yes", integer),
                ],
            },
        }
    ]
    for index, name in enumerate(node_names):
        opcode = "arith.add" if generator.next() & 1 else "arith.sub"
        operation = {
            "id": "value",
            "op": opcode,
            "inputs": [
                {
                    "name": "left",
                    **source("param:value", integer),
                },
                {
                    "name": "right",
                    "type_sha256": integer,
                    "literal": 1,
                },
            ],
            "outputs": [{"name": "value", "type_sha256": integer}],
            "effects": [],
        }
        if index == node_count - 1:
            terminator = {
                "kind": "jump",
                "target": "return",
                "arguments": [source("value:value", integer)],
            }
        elif index < node_count - 2 and generator.next() % 3 == 0:
            terminator = {
                "kind": "branch",
                "condition": source("param:condition", boolean),
                "true_target": node_names[index + 2],
                "true_arguments": [
                    source("param:condition", boolean),
                    source("value:value", integer),
                ],
                "false_target": node_names[index + 1],
                "false_arguments": [
                    source("param:condition", boolean),
                    source("value:value", integer),
                ],
            }
        else:
            terminator = {
                "kind": "jump",
                "target": node_names[index + 1],
                "arguments": [
                    source("param:condition", boolean),
                    source("value:value", integer),
                ],
            }
        blocks.append(
            {
                "name": name,
                "parameters": [
                    {"name": "condition", "type_sha256": boolean},
                    {"name": "value", "type_sha256": integer},
                ],
                "operations": [operation],
                "terminator": terminator,
            }
        )
    blocks.append(
        {
            "name": "return",
            "parameters": [{"name": "value", "type_sha256": integer}],
            "operations": [],
            "terminator": {
                "kind": "return",
                "value": source("param:value", integer),
            },
        }
    )
    return build_structured_function_body_0_3(
        interface, "main", "entry", blocks
    )


def mutate_seeded_dag_invalid_0_3(
    body: dict[str, Any],
    boolean_type: str,
) -> list[dict[str, Any]]:
    cycle = deepcopy(body)
    cycle["blocks"][-2]["terminator"] = {
        "kind": "jump",
        "target": cycle["blocks"][-2]["name"],
        "arguments": [
            {
                "source": "param:condition",
                "type_sha256": boolean_type,
            },
            {
                "source": "value:value",
                "type_sha256": cycle["blocks"][-2]["parameters"][1][
                    "type_sha256"
                ],
            },
        ],
    }
    mistyped = deepcopy(body)
    mistyped["blocks"][0]["terminator"]["arguments"][1][
        "type_sha256"
    ] = boolean_type
    unreachable = deepcopy(body)
    integer_type = body["blocks"][-1]["parameters"][0]["type_sha256"]
    unreachable["blocks"].append(
        {
            "name": "unused",
            "parameters": [{"name": "value", "type_sha256": integer_type}],
            "operations": [],
            "terminator": {
                "kind": "return",
                "value": {
                    "source": "param:value",
                    "type_sha256": integer_type,
                },
            },
        }
    )
    return [
        {"name": "cycle", "body": cycle},
        {"name": "mistyped-edge", "body": mistyped},
        {"name": "unreachable", "body": unreachable},
    ]

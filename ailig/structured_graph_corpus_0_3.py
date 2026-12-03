"""Deterministic acyclic graph corpus for structured AILIG 0.3."""
from __future__ import annotations

from typing import Any

from ailig.structured_control_flow_0_3 import (
    build_structured_function_body_0_3,
)


def build_structured_graph_corpus_0_3(
    interface: dict[str, Any],
) -> list[dict[str, Any]]:
    primitives = {
        descriptor["type"]["name"]: descriptor["type_sha256"]
        for descriptor in interface["types"]
        if descriptor["type"]["kind"] == "primitive"
    }
    boolean = primitives["bool"]
    integer = primitives["i64"]
    entry_parameters = [
        {"name": "condition", "type_sha256": boolean},
        {"name": "no", "type_sha256": integer},
        {"name": "yes", "type_sha256": integer},
    ]

    def source(name: str, identity: str) -> dict[str, Any]:
        return {"source": name, "type_sha256": identity}

    def parameter(name: str = "value") -> list[dict[str, Any]]:
        return [{"name": name, "type_sha256": integer}]

    def returning(name: str) -> dict[str, Any]:
        return {
            "name": name,
            "parameters": parameter(),
            "operations": [],
            "terminator": {
                "kind": "return",
                "value": source("param:value", integer),
            },
        }

    def arguments(condition: bool) -> list[dict[str, Any]]:
        return [
            {"type_sha256": boolean, "value": condition},
            {"type_sha256": integer, "value": 10},
            {"type_sha256": integer, "value": 42},
        ]

    jump_chain = build_structured_function_body_0_3(
        interface,
        "main",
        "entry",
        [
            {
                "name": "entry",
                "parameters": entry_parameters,
                "operations": [],
                "terminator": {
                    "kind": "jump",
                    "target": "middle",
                    "arguments": [source("param:yes", integer)],
                },
            },
            {
                "name": "middle",
                "parameters": parameter(),
                "operations": [],
                "terminator": {
                    "kind": "jump",
                    "target": "return",
                    "arguments": [source("param:value", integer)],
                },
            },
            returning("return"),
        ],
    )

    diamond = build_structured_function_body_0_3(
        interface,
        "main",
        "entry",
        [
            {
                "name": "entry",
                "parameters": entry_parameters,
                "operations": [],
                "terminator": {
                    "kind": "branch",
                    "condition": source("param:condition", boolean),
                    "true_target": "right",
                    "true_arguments": [source("param:yes", integer)],
                    "false_target": "left",
                    "false_arguments": [source("param:no", integer)],
                },
            },
            returning("join"),
            {
                "name": "left",
                "parameters": parameter(),
                "operations": [],
                "terminator": {
                    "kind": "jump",
                    "target": "join",
                    "arguments": [source("param:value", integer)],
                },
            },
            {
                "name": "right",
                "parameters": parameter(),
                "operations": [],
                "terminator": {
                    "kind": "jump",
                    "target": "join",
                    "arguments": [source("param:value", integer)],
                },
            },
        ],
    )

    nested = build_structured_function_body_0_3(
        interface,
        "main",
        "entry",
        [
            {
                "name": "entry",
                "parameters": entry_parameters,
                "operations": [],
                "terminator": {
                    "kind": "branch",
                    "condition": source("param:condition", boolean),
                    "true_target": "outer_true",
                    "true_arguments": [
                        source("param:no", integer),
                        source("param:yes", integer),
                    ],
                    "false_target": "fallback",
                    "false_arguments": [source("param:no", integer)],
                },
            },
            returning("fallback"),
            returning("inner_false"),
            returning("inner_true"),
            {
                "name": "outer_true",
                "parameters": [
                    {"name": "no", "type_sha256": integer},
                    {"name": "yes", "type_sha256": integer},
                ],
                "operations": [
                    {
                        "id": "choose",
                        "op": "cmp.lt",
                        "inputs": [
                            {
                                "name": "left",
                                **source("param:no", integer),
                            },
                            {
                                "name": "right",
                                **source("param:yes", integer),
                            },
                        ],
                        "outputs": [
                            {"name": "value", "type_sha256": boolean}
                        ],
                        "effects": [],
                    }
                ],
                "terminator": {
                    "kind": "branch",
                    "condition": source("choose:value", boolean),
                    "true_target": "inner_true",
                    "true_arguments": [source("param:yes", integer)],
                    "false_target": "inner_false",
                    "false_arguments": [source("param:no", integer)],
                },
            },
        ],
    )

    return [
        {
            "name": "jump-chain",
            "body": jump_chain,
            "arguments": arguments(False),
            "expected": 42,
            "path": ["entry", "middle", "return"],
            "operations": 0,
            "trace": 3,
        },
        {
            "name": "diamond-false",
            "body": diamond,
            "arguments": arguments(False),
            "expected": 10,
            "path": ["entry", "left", "join"],
            "operations": 0,
            "trace": 3,
        },
        {
            "name": "diamond-true",
            "body": diamond,
            "arguments": arguments(True),
            "expected": 42,
            "path": ["entry", "right", "join"],
            "operations": 0,
            "trace": 3,
        },
        {
            "name": "nested-fallback",
            "body": nested,
            "arguments": arguments(False),
            "expected": 10,
            "path": ["entry", "fallback"],
            "operations": 1,
            "trace": 4,
        },
        {
            "name": "nested-true",
            "body": nested,
            "arguments": arguments(True),
            "expected": 42,
            "path": ["entry", "outer_true", "inner_true"],
            "operations": 1,
            "trace": 4,
        },
    ]

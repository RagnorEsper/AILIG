"""Deterministic normative opcode corpus for structured AILIG 0.3."""
from __future__ import annotations

from typing import Any

from ailig.structured_control_flow_0_3 import (
    build_structured_function_body_0_3,
)


def build_structured_opcode_corpus_0_3(
    interface: dict[str, Any],
) -> list[dict[str, Any]]:
    primitives = {
        descriptor["type"]["name"]: descriptor["type_sha256"]
        for descriptor in interface["types"]
        if descriptor["type"]["kind"] == "primitive"
    }
    boolean = primitives["bool"]
    integer = primitives["i64"]
    parameters = [
        {"name": "condition", "type_sha256": boolean},
        {"name": "no", "type_sha256": integer},
        {"name": "yes", "type_sha256": integer},
    ]
    arguments = [
        {"type_sha256": boolean, "value": True},
        {"type_sha256": integer, "value": 10},
        {"type_sha256": integer, "value": 42},
    ]

    def source(name: str, identity: str) -> dict[str, Any]:
        return {"source": name, "type_sha256": identity}

    def output(identity: str) -> list[dict[str, Any]]:
        return [{"name": "value", "type_sha256": identity}]

    def operation_body(
        name: str,
        operation: dict[str, Any],
        expected: int,
    ) -> dict[str, Any]:
        body = build_structured_function_body_0_3(
            interface,
            "main",
            "entry",
            [
                {
                    "name": "entry",
                    "parameters": parameters,
                    "operations": [operation],
                    "terminator": {
                        "kind": "return",
                        "value": source("value:value", integer),
                    },
                }
            ],
        )
        return {
            "name": name,
            "body": body,
            "arguments": arguments,
            "expected": expected,
        }

    def branch_body(
        name: str,
        operation: dict[str, Any],
        expected: int,
    ) -> dict[str, Any]:
        body = build_structured_function_body_0_3(
            interface,
            "main",
            "entry",
            [
                {
                    "name": "entry",
                    "parameters": parameters,
                    "operations": [operation],
                    "terminator": {
                        "kind": "branch",
                        "condition": source("value:value", boolean),
                        "true_target": "true",
                        "true_arguments": [source("param:yes", integer)],
                        "false_target": "false",
                        "false_arguments": [source("param:no", integer)],
                    },
                },
                {
                    "name": "false",
                    "parameters": [
                        {"name": "value", "type_sha256": integer}
                    ],
                    "operations": [],
                    "terminator": {
                        "kind": "return",
                        "value": source("param:value", integer),
                    },
                },
                {
                    "name": "true",
                    "parameters": [
                        {"name": "value", "type_sha256": integer}
                    ],
                    "operations": [],
                    "terminator": {
                        "kind": "return",
                        "value": source("param:value", integer),
                    },
                },
            ],
        )
        return {
            "name": name,
            "body": body,
            "arguments": arguments,
            "expected": expected,
        }

    def binary(opcode: str, left: str, right: str) -> dict[str, Any]:
        return {
            "id": "value",
            "op": opcode,
            "inputs": [
                {"name": "left", **source(left, integer)},
                {"name": "right", **source(right, integer)},
            ],
            "outputs": output(integer),
            "effects": [],
        }

    cases = [
        operation_body(
            "const.int",
            {
                "id": "value",
                "op": "const.int",
                "inputs": [
                    {
                        "name": "literal",
                        "type_sha256": integer,
                        "literal": 7,
                    }
                ],
                "outputs": output(integer),
                "effects": [],
            },
            7,
        ),
        branch_body(
            "const.bool",
            {
                "id": "value",
                "op": "const.bool",
                "inputs": [
                    {
                        "name": "literal",
                        "type_sha256": boolean,
                        "literal": True,
                    }
                ],
                "outputs": output(boolean),
                "effects": [],
            },
            42,
        ),
        operation_body(
            "arith.add",
            binary("arith.add", "param:no", "param:yes"),
            52,
        ),
        operation_body(
            "arith.sub",
            binary("arith.sub", "param:yes", "param:no"),
            32,
        ),
        operation_body(
            "arith.mul",
            binary("arith.mul", "param:no", "param:yes"),
            420,
        ),
        branch_body(
            "cmp.eq",
            {
                **binary("cmp.eq", "param:yes", "param:yes"),
                "outputs": output(boolean),
            },
            42,
        ),
        branch_body(
            "cmp.lt",
            {
                **binary("cmp.lt", "param:no", "param:yes"),
                "outputs": output(boolean),
            },
            42,
        ),
        operation_body(
            "value.select",
            {
                "id": "value",
                "op": "value.select",
                "inputs": [
                    {
                        "name": "condition",
                        **source("param:condition", boolean),
                    },
                    {
                        "name": "if_false",
                        **source("param:no", integer),
                    },
                    {
                        "name": "if_true",
                        **source("param:yes", integer),
                    },
                ],
                "outputs": output(integer),
                "effects": [],
            },
            42,
        ),
    ]
    return cases

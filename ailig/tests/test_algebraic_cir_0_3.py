from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.structured_control_flow_0_3 import build_structured_function_body_0_3
from ailig.structured_linked_execution_limits_0_3 import (
    build_structured_linked_execution_limits_0_3,
)
from ailig.structured_linked_executor_0_3 import (
    execute_structured_linked_module_0_3,
)
from ailig.structured_linked_module_0_3 import build_structured_linked_module_0_3
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.typed_module_0_3 import build_typed_module_interface_0_3
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
AILIG_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig.exe" if os.name == "nt" else "ailig"
)


def source_port(name: str, identity: str, source: str) -> dict:
    return {"name": name, "type_sha256": identity, "source": source}


def output_port(identity: str) -> dict:
    return {"name": "value", "type_sha256": identity}


def edge(identity: str, source: str) -> dict:
    return {"type_sha256": identity, "source": source}


def algebraic_linked() -> tuple[dict, dict[str, str]]:
    boolean = {"kind": "primitive", "name": "bool"}
    u64 = {"kind": "primitive", "name": "u64"}
    text = {
        "kind": "string",
        "max_utf8_bytes": 16,
        "normalization": "none",
    }
    array_type = {"kind": "array", "element": u64, "length": 2}
    record_type = {
        "kind": "record",
        "fields": [
            {"name": "flag", "type": boolean},
            {"name": "number", "type": u64},
        ],
    }
    tuple_type = {"kind": "tuple", "elements": [u64, boolean]}
    variant_type = {
        "kind": "variant",
        "cases": [
            {"name": "failed", "type": text},
            {"name": "ready", "type": u64},
        ],
    }
    option_type = {"kind": "option", "value": u64}
    pipeline_signature = {
        "kind": "function",
        "parameters": [boolean, u64],
        "result": u64,
        "effects": [],
        "abi": "ailig",
    }
    none_signature = {
        "kind": "function",
        "parameters": [],
        "result": option_type,
        "effects": [],
        "abi": "ailig",
    }
    nodes = (
        boolean,
        u64,
        text,
        array_type,
        record_type,
        tuple_type,
        variant_type,
        option_type,
        pipeline_signature,
        none_signature,
    )
    descriptors = sorted(
        [build_language_type_descriptor_0_3("pure", node) for node in nodes],
        key=lambda item: item["type_sha256"],
    )
    ids = {
        json.dumps(item["type"], sort_keys=True): item["type_sha256"]
        for item in descriptors
    }

    def identity(node: dict) -> str:
        return ids[json.dumps(node, sort_keys=True)]

    bool_id = identity(boolean)
    u64_id = identity(u64)
    array_id = identity(array_type)
    record_id = identity(record_type)
    tuple_id = identity(tuple_type)
    variant_id = identity(variant_type)
    option_id = identity(option_type)
    interface = build_typed_module_interface_0_3(
        "algebraic.cir",
        "pure",
        descriptors,
        [
            {
                "name": "make-none",
                "type_sha256": identity(none_signature),
                "export": True,
            },
            {
                "name": "pipeline",
                "type_sha256": identity(pipeline_signature),
                "export": True,
            },
        ],
    )
    pipeline = build_structured_function_body_0_3(
        interface,
        "pipeline",
        "entry",
        [
            {
                "name": "entry",
                "parameters": [
                    {"name": "flag", "type_sha256": bool_id},
                    {"name": "number", "type_sha256": u64_id},
                ],
                "operations": [
                    {
                        "id": "numbers",
                        "op": "array.make",
                        "inputs": [
                            source_port("item0000", u64_id, "param:number"),
                            source_port("item0001", u64_id, "param:number"),
                        ],
                        "outputs": [output_port(array_id)],
                        "effects": [],
                    },
                    {
                        "id": "array-first",
                        "op": "array.get",
                        "selector": 0,
                        "inputs": [source_port("value", array_id, "numbers:value")],
                        "outputs": [output_port(u64_id)],
                        "effects": [],
                    },
                    {
                        "id": "payload",
                        "op": "record.make",
                        "inputs": [
                            source_port("flag", bool_id, "param:flag"),
                            source_port("number", u64_id, "array-first:value"),
                        ],
                        "outputs": [output_port(record_id)],
                        "effects": [],
                    },
                    {
                        "id": "record-number",
                        "op": "record.get",
                        "selector": "number",
                        "inputs": [source_port("value", record_id, "payload:value")],
                        "outputs": [output_port(u64_id)],
                        "effects": [],
                    },
                    {
                        "id": "pair",
                        "op": "tuple.make",
                        "inputs": [
                            source_port("item0000", u64_id, "record-number:value"),
                            source_port("item0001", bool_id, "param:flag"),
                        ],
                        "outputs": [output_port(tuple_id)],
                        "effects": [],
                    },
                    {
                        "id": "first",
                        "op": "tuple.get",
                        "selector": 0,
                        "inputs": [source_port("value", tuple_id, "pair:value")],
                        "outputs": [output_port(u64_id)],
                        "effects": [],
                    },
                    {
                        "id": "tagged",
                        "op": "variant.make",
                        "selector": "ready",
                        "inputs": [source_port("payload", u64_id, "first:value")],
                        "outputs": [output_port(variant_id)],
                        "effects": [],
                    },
                    {
                        "id": "is-ready",
                        "op": "variant.is-case",
                        "selector": "ready",
                        "inputs": [source_port("value", variant_id, "tagged:value")],
                        "outputs": [output_port(bool_id)],
                        "effects": [],
                    },
                    {
                        "id": "untagged",
                        "op": "variant.case-value",
                        "selector": "ready",
                        "inputs": [source_port("value", variant_id, "tagged:value")],
                        "outputs": [output_port(u64_id)],
                        "effects": [],
                    },
                    {
                        "id": "optional",
                        "op": "option.some",
                        "inputs": [source_port("payload", u64_id, "untagged:value")],
                        "outputs": [output_port(option_id)],
                        "effects": [],
                    },
                    {
                        "id": "is-some",
                        "op": "option.is-some",
                        "inputs": [source_port("value", option_id, "optional:value")],
                        "outputs": [output_port(bool_id)],
                        "effects": [],
                    },
                    {
                        "id": "unwrapped",
                        "op": "option.some-value",
                        "inputs": [source_port("value", option_id, "optional:value")],
                        "outputs": [output_port(u64_id)],
                        "effects": [],
                    },
                ],
                "terminator": {
                    "kind": "return",
                    "value": edge(u64_id, "unwrapped:value"),
                },
            }
        ],
    )
    make_none = build_structured_function_body_0_3(
        interface,
        "make-none",
        "entry",
        [
            {
                "name": "entry",
                "parameters": [],
                "operations": [
                    {
                        "id": "absent",
                        "op": "option.none",
                        "inputs": [],
                        "outputs": [output_port(option_id)],
                        "effects": [],
                    }
                ],
                "terminator": {
                    "kind": "return",
                    "value": edge(option_id, "absent:value"),
                },
            }
        ],
    )
    linked = build_structured_linked_module_0_3(
        interface,
        {"make-none": make_none, "pipeline": pipeline},
        ["make-none", "pipeline"],
    )
    return linked, {"bool": bool_id, "u64": u64_id, "option": option_id}


class AlgebraicCir03Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.linked, self.ids = algebraic_linked()
        self.limits = build_structured_linked_execution_limits_0_3(
            16, 32, 16, 64, 256
        )

    def test_array_record_tuple_variant_and_option_execute_as_one_typed_pipeline(self) -> None:
        arguments = [
            {"type_sha256": self.ids["bool"], "value": True},
            {"type_sha256": self.ids["u64"], "value": 42},
        ]
        receipt = execute_structured_linked_module_0_3(
            self.linked, "pipeline", arguments, self.limits
        )
        self.assertEqual(42, receipt["result"]["value"])
        operations = [
            item["op"] for item in receipt["trace"] if "op" in item
        ]
        self.assertEqual(
            [
                "array.make",
                "array.get",
                "record.make",
                "record.get",
                "tuple.make",
                "tuple.get",
                "variant.make",
                "variant.is-case",
                "variant.case-value",
                "option.some",
                "option.is-some",
                "option.some-value",
            ],
            operations,
        )

    def test_none_has_canonical_tag_only_representation(self) -> None:
        receipt = execute_structured_linked_module_0_3(
            self.linked, "make-none", [], self.limits
        )
        self.assertEqual(
            {"case": "none"},
            receipt["result"]["value"],
        )

    def test_wrong_case_extraction_fails_closed_at_runtime(self) -> None:
        arguments = [
            {"type_sha256": self.ids["bool"], "value": True},
            {"type_sha256": self.ids["u64"], "value": 42},
        ]
        with self.assertRaisesRegex(ValidationError, "Variant case is not ready"):
            execute_structured_linked_module_0_3(
                self.linked,
                "pipeline",
                arguments,
                self.limits,
                input_overrides={
                    ("pipeline", "entry", "untagged", "value"): {
                        "case": "failed",
                        "value": "failure",
                    }
                },
            )
        with self.assertRaisesRegex(ValidationError, "Option case is not some"):
            execute_structured_linked_module_0_3(
                self.linked,
                "pipeline",
                arguments,
                self.limits,
                input_overrides={
                    ("pipeline", "entry", "unwrapped", "value"): {
                        "case": "none"
                    }
                },
            )

    def test_selectors_are_statically_bounded_by_the_descriptor(self) -> None:
        body = next(
            item for item in self.linked["bodies"]
            if item["function"] == "pipeline"
        )
        for operation_id, invalid_selector in (
            ("array-first", 2),
            ("record-number", "missing"),
            ("first", 2),
            ("tagged", "missing"),
            ("is-ready", "missing"),
            ("untagged", "missing"),
        ):
            with self.subTest(operation=operation_id):
                blocks = deepcopy(body["blocks"])
                operation = next(
                    item
                    for item in blocks[0]["operations"]
                    if item["id"] == operation_id
                )
                operation["selector"] = invalid_selector
                with self.assertRaisesRegex(
                    ValidationError, "signature mismatch"
                ):
                    build_structured_function_body_0_3(
                        self.linked["interface"],
                        "pipeline",
                        "entry",
                        blocks,
                    )

    def test_option_payload_type_is_statically_exact(self) -> None:
        body = next(
            item for item in self.linked["bodies"]
            if item["function"] == "pipeline"
        )
        blocks = deepcopy(body["blocks"])
        operation = next(
            item
            for item in blocks[0]["operations"]
            if item["id"] == "optional"
        )
        operation["inputs"][0] = source_port(
            "payload", self.ids["bool"], "param:flag"
        )
        with self.assertRaisesRegex(ValidationError, "signature mismatch"):
            build_structured_function_body_0_3(
                self.linked["interface"], "pipeline", "entry", blocks
            )

    def test_python_and_rust_receipts_are_identical(self) -> None:
        if not AILIG_BINARY.exists():
            self.skipTest("AILIG binary is not built")
        cases = [
            ("pipeline", [
                {"type_sha256": self.ids["bool"], "value": True},
                {"type_sha256": self.ids["u64"], "value": 42},
            ]),
            ("make-none", []),
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            linked_path = root / "linked.json"
            limits_path = root / "limits.json"
            arguments_path = root / "arguments.json"
            linked_path.write_text(json.dumps(self.linked), encoding="utf-8")
            limits_path.write_text(json.dumps(self.limits), encoding="utf-8")
            for entrypoint, arguments in cases:
                arguments_path.write_text(
                    json.dumps(arguments), encoding="utf-8"
                )
                process = subprocess.run(
                    [
                        str(AILIG_BINARY),
                        "execute-structured-linked-bounded-0.3",
                        str(linked_path),
                        entrypoint,
                        str(arguments_path),
                        str(limits_path),
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )
                self.assertEqual(0, process.returncode, process.stderr)
                python_receipt = execute_structured_linked_module_0_3(
                    self.linked, entrypoint, arguments, self.limits
                )
                self.assertEqual(python_receipt, json.loads(process.stdout))


if __name__ == "__main__":
    unittest.main()

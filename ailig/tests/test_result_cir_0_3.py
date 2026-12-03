from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.structured_control_flow_0_3 import build_structured_function_body_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.structured_linked_executor_0_3 import execute_structured_linked_module_0_3
from ailig.structured_linked_module_0_3 import build_structured_linked_module_0_3
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.typed_module_0_3 import build_typed_module_interface_0_3
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
AILIG_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig.exe" if os.name == "nt" else "ailig")


def port(name: str, identity: str, source: str) -> dict:
    return {"name": name, "type_sha256": identity, "source": source}


def edge(identity: str, source: str) -> dict:
    return {"type_sha256": identity, "source": source}


def result_linked() -> tuple[dict, dict[str, str]]:
    boolean = {"kind": "primitive", "name": "bool"}
    u64 = {"kind": "primitive", "name": "u64"}
    error = {"kind": "string", "max_utf8_bytes": 16, "normalization": "none"}
    result = {"kind": "result", "ok": u64, "error": error}
    signature = {"kind": "function", "parameters": [result], "result": result, "effects": [], "abi": "ailig"}
    extraction_signature = {"kind": "function", "parameters": [result], "result": u64, "effects": [], "abi": "ailig"}
    descriptors = sorted(
        [build_language_type_descriptor_0_3("pure", node) for node in (boolean, u64, error, result, signature, extraction_signature)],
        key=lambda item: item["type_sha256"],
    )
    ids = {json.dumps(item["type"], sort_keys=True): item["type_sha256"] for item in descriptors}
    bool_id, u64_id, error_id, result_id = (ids[json.dumps(node, sort_keys=True)] for node in (boolean, u64, error, result))
    signature_id = ids[json.dumps(signature, sort_keys=True)]
    extraction_signature_id = ids[json.dumps(extraction_signature, sort_keys=True)]
    interface = build_typed_module_interface_0_3(
        "result.cir", "pure", descriptors,
        [
            {"name": "propagate", "type_sha256": signature_id, "export": True},
            {"name": "unsafe-extract", "type_sha256": extraction_signature_id, "export": True},
        ],
    )
    blocks = [
        {
            "name": "entry",
            "parameters": [{"name": "incoming", "type_sha256": result_id}],
            "operations": [{
                "id": "is-ok", "op": "result.is-ok",
                "inputs": [port("value", result_id, "param:incoming")],
                "outputs": [{"name": "value", "type_sha256": bool_id}], "effects": [],
            }],
            "terminator": {
                "kind": "branch", "condition": edge(bool_id, "is-ok:value"),
                "true_target": "success", "true_arguments": [edge(result_id, "param:incoming")],
                "false_target": "error", "false_arguments": [edge(result_id, "param:incoming")],
            },
        },
        {
            "name": "error",
            "parameters": [{"name": "incoming", "type_sha256": result_id}],
            "operations": [
                {"id": "payload", "op": "result.error-value", "inputs": [port("value", result_id, "param:incoming")], "outputs": [{"name": "value", "type_sha256": error_id}], "effects": []},
                {"id": "propagated", "op": "result.error", "inputs": [port("payload", error_id, "payload:value")], "outputs": [{"name": "value", "type_sha256": result_id}], "effects": []},
            ],
            "terminator": {"kind": "return", "value": edge(result_id, "propagated:value")},
        },
        {
            "name": "success",
            "parameters": [{"name": "incoming", "type_sha256": result_id}],
            "operations": [
                {"id": "payload", "op": "result.ok-value", "inputs": [port("value", result_id, "param:incoming")], "outputs": [{"name": "value", "type_sha256": u64_id}], "effects": []},
                {"id": "propagated", "op": "result.ok", "inputs": [port("payload", u64_id, "payload:value")], "outputs": [{"name": "value", "type_sha256": result_id}], "effects": []},
            ],
            "terminator": {"kind": "return", "value": edge(result_id, "propagated:value")},
        },
    ]
    body = build_structured_function_body_0_3(interface, "propagate", "entry", blocks)
    unsafe = build_structured_function_body_0_3(interface, "unsafe-extract", "entry", [{
        "name": "entry", "parameters": [{"name": "incoming", "type_sha256": result_id}],
        "operations": [{"id": "payload", "op": "result.ok-value", "inputs": [port("value", result_id, "param:incoming")], "outputs": [{"name": "value", "type_sha256": u64_id}], "effects": []}],
        "terminator": {"kind": "return", "value": edge(u64_id, "payload:value")},
    }])
    return build_structured_linked_module_0_3(interface, {"propagate": body, "unsafe-extract": unsafe}, ["propagate", "unsafe-extract"]), {"result": result_id}


class ResultCir03Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.linked, self.ids = result_linked()
        self.limits = build_structured_linked_execution_limits_0_3(4, 20, 30, 64, 256)

    def execute(self, value: dict) -> dict:
        return execute_structured_linked_module_0_3(
            self.linked, "propagate", [{"type_sha256": self.ids["result"], "value": value}], self.limits
        )

    def test_ok_and_error_are_explicitly_matched_and_reconstructed(self) -> None:
        for value in ({"case": "ok", "value": 42}, {"case": "error", "value": "falha"}):
            with self.subTest(case=value["case"]):
                receipt = self.execute(value)
                self.assertEqual(value, receipt["result"]["value"])
                operations = [item.get("op") for item in receipt["trace"] if "op" in item]
                self.assertIn("result.is-ok", operations)
                self.assertIn(f"result.{value['case']}-value", operations)
                self.assertIn(f"result.{value['case']}", operations)
                opposite = "error" if value["case"] == "ok" else "ok"
                self.assertNotIn(f"result.{opposite}-value", operations)

    def test_wrong_case_extraction_is_a_structured_failure(self) -> None:
        body = next(item for item in self.linked["bodies"] if item["function"] == "propagate")
        blocks = deepcopy(body["blocks"])
        success = next(item for item in blocks if item["name"] == "success")
        success["operations"][0]["op"] = "result.error-value"
        with self.assertRaisesRegex(ValidationError, "signature mismatch"):
            build_structured_function_body_0_3(self.linked["interface"], "propagate", "entry", blocks)
        with self.assertRaisesRegex(ValidationError, "Result case is not ok"):
            execute_structured_linked_module_0_3(
                self.linked, "unsafe-extract",
                [{"type_sha256": self.ids["result"], "value": {"case": "error", "value": "falha"}}],
                self.limits,
            )

    def test_python_and_rust_receipts_are_identical(self) -> None:
        if not AILIG_BINARY.exists():
            self.skipTest("AILIG binary is not built")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            linked = root / "linked.json"; arguments = root / "arguments.json"; limits = root / "limits.json"
            linked.write_text(json.dumps(self.linked), encoding="utf-8")
            limits.write_text(json.dumps(self.limits), encoding="utf-8")
            for value in ({"case": "ok", "value": 42}, {"case": "error", "value": "falha"}):
                args = [{"type_sha256": self.ids["result"], "value": value}]
                arguments.write_text(json.dumps(args), encoding="utf-8")
                process = subprocess.run(
                    [str(AILIG_BINARY), "execute-structured-linked-bounded-0.3", str(linked), "propagate", str(arguments), str(limits)],
                    capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(0, process.returncode, process.stderr)
                self.assertEqual(self.execute(value), json.loads(process.stdout))


if __name__ == "__main__":
    unittest.main()

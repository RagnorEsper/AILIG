from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.bounded_executor_0_3 import execute_typed_function_body_0_3, validate_bounded_execution_receipt_0_3
from ailig.tests.test_typed_function_body_0_3 import valid_body
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.typed_function_body_0_3 import build_typed_function_body_0_3
from ailig.typed_module_0_3 import build_typed_module_interface_0_3
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
AILIG_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig.exe" if os.name == "nt" else "ailig")


def bytes_body() -> dict:
    small_node = {"kind": "bytes", "max_bytes": 4}; large_node = {"kind": "bytes", "max_bytes": 8}
    small = build_language_type_descriptor_0_3("pure", small_node)
    large = build_language_type_descriptor_0_3("pure", large_node)
    signature = build_language_type_descriptor_0_3("pure", {"kind": "function", "parameters": [small_node, small_node], "result": large_node, "effects": [], "abi": "ailig"})
    interface = build_typed_module_interface_0_3("bytes.concat", "pure", sorted([small, large, signature], key=lambda item: item["type_sha256"]), [{"name": "concat", "type_sha256": signature["type_sha256"], "export": True}])
    return build_typed_function_body_0_3(interface, "concat", [{"name": "left", "type_sha256": small["type_sha256"]}, {"name": "right", "type_sha256": small["type_sha256"]}], [
        {"id": "joined", "op": "bytes.concat", "inputs": [{"name": "left", "type_sha256": small["type_sha256"], "source": "param:left"}, {"name": "right", "type_sha256": small["type_sha256"], "source": "param:right"}], "outputs": [{"name": "value", "type_sha256": large["type_sha256"]}], "effects": []},
        {"id": "return", "op": "result.return", "inputs": [{"name": "value", "type_sha256": large["type_sha256"], "source": "joined:value"}], "outputs": [], "effects": []},
    ])


class BoundedExecutor03Tests(unittest.TestCase):
    def test_string_concat_executes_with_capacity_accounting(self) -> None:
        receipt = execute_typed_function_body_0_3(valid_body(), ["olá", " mundo"], max_live_capacity_bytes=32)
        self.assertEqual("olá mundo", receipt["result"]["value"])
        self.assertEqual({"argument_capacity_bytes": 16, "peak_live_capacity_bytes": 32}, receipt["usage"])
        self.assertEqual(["joined", "return"], [entry["operation"] for entry in receipt["trace"]])

    def test_bytes_concat_uses_canonical_base64url(self) -> None:
        receipt = execute_typed_function_body_0_3(bytes_body(), [{"bytes": "AAE"}, {"bytes": "_w"}], max_live_capacity_bytes=16)
        self.assertEqual({"bytes": "AAH_"}, receipt["result"]["value"])

    def test_declared_capacity_not_occupied_length_enforces_limit(self) -> None:
        with self.assertRaisesRegex(ValidationError, "capacity exceeds"):
            execute_typed_function_body_0_3(valid_body(), ["", ""], max_live_capacity_bytes=31)

    def test_receipt_tampering_is_rejected_by_reexecution(self) -> None:
        body = valid_body(); receipt = execute_typed_function_body_0_3(body, ["a", "b"])
        tampered = deepcopy(receipt); tampered["result"]["value"] = "ab!"
        with self.assertRaisesRegex(ValidationError, "mismatch"):
            validate_bounded_execution_receipt_0_3(tampered, body)

    def test_argument_capacity_is_checked_before_execution(self) -> None:
        with self.assertRaisesRegex(ValidationError, "UTF-8 capacity"):
            execute_typed_function_body_0_3(valid_body(), ["123456789", ""])

    def test_python_and_rust_receipts_are_identical(self) -> None:
        if not AILIG_BINARY.exists():
            self.skipTest("AILIG binary is not built")
        body = valid_body(); expected = execute_typed_function_body_0_3(body, ["olá", " mundo"], max_live_capacity_bytes=32)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "body.json"; path.write_text(json.dumps(body), encoding="utf-8")
            result = subprocess.run([str(AILIG_BINARY), "execute-bounded-body-0.3", str(path), json.dumps(["olá", " mundo"], ensure_ascii=False), "32"], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual(expected, json.loads(result.stdout))
            self.assertEqual(expected["receipt_sha256"], json.loads(result.stdout)["receipt_sha256"])


if __name__ == "__main__":
    unittest.main()

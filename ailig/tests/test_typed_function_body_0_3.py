from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.typed_function_body_0_3 import build_typed_function_body_0_3, validate_typed_function_body_0_3
from ailig.typed_module_0_3 import build_typed_module_interface_0_3
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
AILIG_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig.exe" if os.name == "nt" else "ailig")


def fixture() -> tuple[dict, dict[str, str]]:
    nodes = {
        "small": {"kind": "string", "max_utf8_bytes": 8, "normalization": "none"},
        "large": {"kind": "string", "max_utf8_bytes": 16, "normalization": "none"},
        "bytes": {"kind": "bytes", "max_bytes": 8},
        "bool": {"kind": "primitive", "name": "bool"},
        "u64": {"kind": "primitive", "name": "u64"},
    }
    descriptors = {name: build_language_type_descriptor_0_3("pure", node) for name, node in nodes.items()}
    signature = build_language_type_descriptor_0_3(
        "pure", {"kind": "function", "parameters": [nodes["small"], nodes["small"]], "result": nodes["large"], "effects": [], "abi": "ailig"}
    )
    all_types = sorted([*descriptors.values(), signature], key=lambda item: item["type_sha256"])
    interface = build_typed_module_interface_0_3(
        "text.concat", "pure", all_types,
        [{"name": "concat", "type_sha256": signature["type_sha256"], "export": True}],
    )
    return interface, {name: descriptor["type_sha256"] for name, descriptor in descriptors.items()}


def valid_body() -> dict:
    interface, types = fixture()
    return build_typed_function_body_0_3(
        interface, "concat",
        [{"name": "left", "type_sha256": types["small"]}, {"name": "right", "type_sha256": types["small"]}],
        [
            {"id": "joined", "op": "string.concat", "inputs": [
                {"name": "left", "type_sha256": types["small"], "source": "param:left"},
                {"name": "right", "type_sha256": types["small"], "source": "param:right"},
            ], "outputs": [{"name": "value", "type_sha256": types["large"]}], "effects": []},
            {"id": "return", "op": "result.return", "inputs": [
                {"name": "value", "type_sha256": types["large"], "source": "joined:value"}
            ], "outputs": [], "effects": []},
        ],
    )


class TypedFunctionBody03Tests(unittest.TestCase):
    def test_concat_has_static_capacity_proof(self) -> None:
        body = valid_body()
        validate_typed_function_body_0_3(body)

    def test_concat_rejects_insufficient_result_capacity(self) -> None:
        body = valid_body(); small = body["parameters"][0]["type_sha256"]
        body["operations"][0]["outputs"][0]["type_sha256"] = small
        with self.assertRaisesRegex(ValidationError, "capacity proof"):
            build_typed_function_body_0_3(body["interface"], body["function"], body["parameters"], body["operations"])

    def test_noncanonical_base64url_is_rejected(self) -> None:
        interface, types = fixture()
        operations = [
            {"id": "data", "op": "const.bytes", "inputs": [{"name": "literal", "type_sha256": types["bytes"], "literal": {"bytes": "YQ=="}}], "outputs": [{"name": "value", "type_sha256": types["bytes"]}], "effects": []},
            {"id": "return", "op": "result.return", "inputs": [{"name": "value", "type_sha256": types["large"], "source": "param:left"}], "outputs": [], "effects": []},
        ]
        with self.assertRaisesRegex(ValidationError, "base64url"):
            build_typed_function_body_0_3(interface, "concat", [{"name": "left", "type_sha256": types["small"]}, {"name": "right", "type_sha256": types["small"]}], operations)

    def test_tampering_is_rejected(self) -> None:
        body = valid_body(); body["body_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValidationError, "identity mismatch"):
            validate_typed_function_body_0_3(body)

    def test_return_must_be_last_and_unique(self) -> None:
        body = valid_body(); body["operations"].reverse()
        with self.assertRaises(ValidationError):
            build_typed_function_body_0_3(body["interface"], body["function"], body["parameters"], body["operations"])

    def test_python_body_is_accepted_by_independent_rust_validator(self) -> None:
        if not AILIG_BINARY.exists():
            self.skipTest("AILIG binary is not built")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "body.json"
            path.write_text(json.dumps(valid_body()), encoding="utf-8")
            result = subprocess.run(
                [str(AILIG_BINARY), "typed-function-body-v3", str(path)],
                capture_output=True, text=True,
            )
            self.assertEqual(0, result.returncode, result.stderr)

    def test_string_constant_length_and_equality_share_typed_ssa(self) -> None:
        interface, types = fixture()
        body = build_typed_function_body_0_3(
            interface, "concat",
            [{"name": "left", "type_sha256": types["small"]}, {"name": "right", "type_sha256": types["small"]}],
            [
                {"id": "constant", "op": "const.string", "inputs": [{"name": "literal", "type_sha256": types["large"], "literal": "olá"}], "outputs": [{"name": "value", "type_sha256": types["large"]}], "effects": []},
                {"id": "equal", "op": "string.eq", "inputs": [{"name": "left", "type_sha256": types["small"], "source": "param:left"}, {"name": "right", "type_sha256": types["small"], "source": "param:right"}], "outputs": [{"name": "value", "type_sha256": types["bool"]}], "effects": []},
                {"id": "length", "op": "string.byte-length", "inputs": [{"name": "value", "type_sha256": types["small"], "source": "param:left"}], "outputs": [{"name": "value", "type_sha256": types["u64"]}], "effects": []},
                {"id": "return", "op": "result.return", "inputs": [{"name": "value", "type_sha256": types["large"], "source": "constant:value"}], "outputs": [], "effects": []},
            ],
        )
        validate_typed_function_body_0_3(body)


if __name__ == "__main__":
    unittest.main()

from dataclasses import replace
import json
import os
import subprocess
import unittest
from pathlib import Path

from ailig.function_module_0_2 import encode_function_module_0_2
from ailig.semantic_ir import (
    Literal,
    Operation,
    Port,
    SemanticFunction,
    SemanticFunctionModule,
    SemanticParameter,
    decode_semantic_function_module,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "conformance" / "function_module_0_2.json"
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig-validator.exe" if os.name == "nt" else "ailig-validator")


def _identity(name: str, parameter: str = "input") -> SemanticFunction:
    return SemanticFunction(
        name=name,
        exported=name == "main",
        parameters=(SemanticParameter(parameter, "i32"),),
        result_type="i32",
        operations=(
            Operation(
                "value",
                "arith.add",
                (
                    Port("left", "i32", source=f"param:{parameter}"),
                    Port("right", "i32", source=f"param:{parameter}"),
                ),
                (Port("value", "i32"),),
            ),
            Operation(
                "return",
                "result.return",
                (Port("value", "i32", source="value"),),
                (),
            ),
        ),
    )


class SemanticFunctionScopeTests(unittest.TestCase):
    def test_local_names_can_repeat_across_functions(self) -> None:
        SemanticFunctionModule(
            "tests.scopes",
            (_identity("helper"), _identity("main")),
        ).validate()

    def test_local_name_cannot_collide_with_parameter(self) -> None:
        function = _identity("main", parameter="value")
        with self.assertRaisesRegex(ValueError, "duplicate scoped name"):
            function.validate()

    def test_reference_cannot_cross_function_scope(self) -> None:
        function = _identity("main")
        operation = replace(
            function.operations[0],
            inputs=(
                Port("left", "i32", source="helper.value"),
                Port("right", "i32", source="param:input"),
            ),
        )
        with self.assertRaisesRegex(ValueError, "unresolved or mistyped source"):
            replace(
                function, operations=(operation, function.operations[1])
            ).validate()

    def test_projects_interface_and_one_body_per_function(self) -> None:
        interface, bodies = encode_function_module_0_2(
            SemanticFunctionModule(
                "tests.scopes",
                (_identity("helper"), _identity("main")),
            )
        )
        self.assertEqual(
            [function["name"] for function in interface["functions"]],
            ["helper", "main"],
        )
        self.assertEqual(set(bodies), {"helper", "main"})
        self.assertEqual(
            bodies["main"]["operations"][0]["inputs"][0]["source"],
            "param:input",
        )
        self.assertNotEqual(
            bodies["helper"]["body_sha256"], bodies["main"]["body_sha256"]
        )

    def test_python_and_rust_emit_identical_function_module(self) -> None:
        module = decode_semantic_function_module(
            json.loads(FIXTURE.read_text(encoding="utf-8"))
        )
        interface, bodies = encode_function_module_0_2(module)
        rust = json.loads(
            subprocess.run(
                [str(RUST_BINARY), "emit-function-module-0.2", str(FIXTURE)],
                check=True,
                capture_output=True,
                text=True,
            ).stdout
        )
        self.assertEqual(interface, rust["interface"])
        self.assertEqual(bodies, rust["bodies"])

    def test_pure_call_signature_and_acyclic_graph(self) -> None:
        helper = _identity("helper")
        main = SemanticFunction(
            "main",
            True,
            (SemanticParameter("input", "i32"),),
            "i32",
            (
                Operation(
                    "value",
                    "call.pure",
                    (Port("input", "i32", source="param:input"),),
                    (Port("value", "i32"),),
                    callee="helper",
                ),
                Operation(
                    "return",
                    "result.return",
                    (Port("value", "i32", source="value"),),
                    (),
                ),
            ),
        )
        module = SemanticFunctionModule("tests.call", (helper, main)).validate()
        _, bodies = encode_function_module_0_2(module)
        self.assertEqual(bodies["main"]["operations"][0]["op"], "call.pure")
        self.assertEqual(bodies["main"]["operations"][0]["callee"], "helper")

    def test_pure_call_rejects_cycle(self) -> None:
        def caller(name: str, callee: str, exported: bool) -> SemanticFunction:
            return SemanticFunction(
                name,
                exported,
                (SemanticParameter("input", "i32"),),
                "i32",
                (
                    Operation(
                        "value",
                        "call.pure",
                        (Port("input", "i32", source="param:input"),),
                        (Port("value", "i32"),),
                        callee=callee,
                    ),
                    Operation(
                        "return",
                        "result.return",
                        (Port("value", "i32", source="value"),),
                        (),
                    ),
                ),
            )

        with self.assertRaisesRegex(ValueError, "acyclic"):
            SemanticFunctionModule(
                "tests.recursion",
                (caller("left", "right", False), caller("right", "left", True)),
            ).validate()


if __name__ == "__main__":
    unittest.main()

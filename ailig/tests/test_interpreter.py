from __future__ import annotations

import copy
import unittest
from pathlib import Path

from ailig.execution_differential import generate_execution_cases
from ailig.interpreter import ExecutionError, execute_module
from ailig.pure_fuzz import generate_fuzz_cases
from ailig.validator import ValidationError, canonical_hash, load_json


ROOT = Path(__file__).resolve().parents[1]
POSITIVE = ROOT / "corpus" / "positive"


class PureInterpreterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.module = load_json(POSITIVE / "pure_add.module.json")

    def test_executes_pure_addition_by_dependency_graph(self) -> None:
        result = execute_module(self.module)
        self.assertEqual("i64", result.result.type)
        self.assertEqual(5, result.result.value)
        self.assertEqual(("left", "right", "sum", "return"), result.trace)
        self.assertEqual(canonical_hash(self.module), result.module_hash)
        self.assertEqual([], result.as_dict()["effects"])

    def test_textual_operation_order_does_not_change_execution(self) -> None:
        reordered = copy.deepcopy(self.module)
        reordered["operations"] = list(reversed(reordered["operations"]))
        result = execute_module(reordered)
        self.assertEqual(5, result.result.value)
        self.assertEqual(("left", "right", "sum", "return"), result.trace)

    def test_subtraction_and_multiplication_are_checked(self) -> None:
        for operation, expected in (("arith.sub", -1), ("arith.mul", 6)):
            with self.subTest(operation=operation):
                module = copy.deepcopy(self.module)
                module["operations"][2]["op"] = operation
                self.assertEqual(expected, execute_module(module).result.value)

        overflow = copy.deepcopy(self.module)
        overflow["operations"][0]["outputs"][0]["value"] = 2**62
        overflow["operations"][1]["outputs"][0]["value"] = 4
        overflow["operations"][2]["op"] = "arith.mul"
        with self.assertRaisesRegex(ExecutionError, "i64 overflow"):
            execute_module(overflow)

    def test_boolean_literal_and_integer_comparisons(self) -> None:
        for operation, expected in (("cmp.eq", False), ("cmp.lt", True)):
            with self.subTest(operation=operation):
                module = copy.deepcopy(self.module)
                module["operations"][2]["op"] = operation
                module["operations"][2]["outputs"][0]["type"] = "bool"
                module["operations"][3]["inputs"][0]["type"] = "bool"
                self.assertIs(expected, execute_module(module).result.value)

        literal = copy.deepcopy(self.module)
        literal["operations"] = [
            {"id": "flag", "op": "const.bool", "inputs": [], "outputs": [{"name": "flag", "type": "bool", "value": True}], "effects": [], "contracts": []},
            {"id": "return", "op": "result.return", "inputs": [{"name": "flag", "type": "bool", "from": "flag"}], "outputs": [], "effects": [], "contracts": []},
        ]
        literal["entrypoints"] = ["return"]
        self.assertIs(True, execute_module(literal).result.value)
        literal["operations"][0]["outputs"][0]["value"] = 1
        with self.assertRaisesRegex(ValidationError, "bool literal"):
            execute_module(literal)

    def test_typed_value_select(self) -> None:
        for condition, expected in ((True, 2), (False, 3)):
            with self.subTest(condition=condition):
                module = copy.deepcopy(self.module)
                module["operations"].insert(0, {
                    "id": "condition", "op": "const.bool", "inputs": [],
                    "outputs": [{"name": "condition", "type": "bool", "value": condition}],
                    "effects": [], "contracts": [],
                })
                selector = module["operations"][3]
                selector["id"] = "selected"
                selector["op"] = "value.select"
                selector["inputs"] = [
                    {"name": "condition", "type": "bool", "from": "condition"},
                    {"name": "left", "type": "i64", "from": "left"},
                    {"name": "right", "type": "i64", "from": "right"},
                ]
                selector["outputs"] = [{"name": "selected", "type": "i64"}]
                module["operations"][4]["inputs"] = [{"name": "selected", "type": "i64", "from": "selected"}]
                self.assertEqual(expected, execute_module(module).result.value)

    def test_rejects_non_pure_profile_before_execution(self) -> None:
        writer = load_json(POSITIVE / "file_writer.module.json")
        with self.assertRaisesRegex(ExecutionError, "only profile pure"):
            execute_module(writer)

    def test_rejects_i32_overflow_without_wrap(self) -> None:
        overflow = copy.deepcopy(self.module)
        overflow["operations"][0]["outputs"][0].update(type="i32", value=2**31 - 1)
        overflow["operations"][1]["outputs"][0].update(type="i32", value=1)
        for port in overflow["operations"][2]["inputs"]:
            port["type"] = "i32"
        overflow["operations"][2]["outputs"][0]["type"] = "i32"
        overflow["operations"][3]["inputs"][0]["type"] = "i32"
        with self.assertRaisesRegex(ExecutionError, "i32 overflow"):
            execute_module(overflow)

    def test_detects_dependency_cycle(self) -> None:
        cyclic = copy.deepcopy(self.module)
        cyclic["operations"] = [
            {
                "id": "a",
                "op": "arith.add",
                "inputs": [
                    {"name": "x", "type": "i64", "from": "b"},
                    {"name": "seed", "type": "i64", "value": 1},
                ],
                "outputs": [{"name": "x", "type": "i64"}],
                "effects": [],
                "contracts": [],
            },
            {
                "id": "b",
                "op": "arith.add",
                "inputs": [
                    {"name": "x", "type": "i64", "from": "a"},
                    {"name": "seed", "type": "i64", "value": 1},
                ],
                "outputs": [{"name": "x", "type": "i64"}],
                "effects": [],
                "contracts": [],
            },
            {
                "id": "return",
                "op": "result.return",
                "inputs": [{"name": "x", "type": "i64", "from": "a"}],
                "outputs": [],
                "effects": [],
                "contracts": [],
            },
        ]
        with self.assertRaisesRegex((ValidationError, ExecutionError), "dependency cycle detected"):
            execute_module(cyclic)

    def test_requires_entrypoint_when_multiple_are_declared(self) -> None:
        multiple = copy.deepcopy(self.module)
        multiple["entrypoints"] = ["return", "sum"]
        with self.assertRaisesRegex(ExecutionError, "entrypoint is required"):
            execute_module(multiple)
        self.assertEqual(5, execute_module(multiple, "return").result.value)

    def test_entrypoint_must_return_a_result(self) -> None:
        multiple = copy.deepcopy(self.module)
        multiple["entrypoints"] = ["return", "sum"]
        with self.assertRaisesRegex(ExecutionError, "must use result.return"):
            execute_module(multiple, "sum")

    def test_generated_execution_cases_match_python_expectations(self) -> None:
        cases = generate_execution_cases()
        self.assertEqual(69, len(cases))
        self.assertEqual(69, len({case.name for case in cases}))
        for case in cases:
            with self.subTest(case=case.name):
                try:
                    execute_module(case.module)
                except (ValidationError, ExecutionError):
                    succeeded = False
                else:
                    succeeded = True
                self.assertEqual(case.expected_success, succeeded)

    def test_seeded_fuzz_generator_is_reproducible(self) -> None:
        left = generate_fuzz_cases(seed=12345, count=20)
        right = generate_fuzz_cases(seed=12345, count=20)
        self.assertEqual(left, right)
        self.assertEqual(16, sum(case.expected_success for case in left))
        self.assertEqual(4, sum(not case.expected_success for case in left))
        for case in left:
            with self.subTest(case=case.name):
                try:
                    execute_module(case.module)
                except (ValidationError, ExecutionError):
                    succeeded = False
                else:
                    succeeded = True
                self.assertEqual(case.expected_success, succeeded)


if __name__ == "__main__":
    unittest.main()

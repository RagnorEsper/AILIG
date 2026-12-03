from __future__ import annotations

import unittest

from ailig.semantic_ir import Literal, Operation, Port, SemanticModule


class SemanticModuleOrderTests(unittest.TestCase):
    def test_forward_reference_is_validated_by_dependency_graph(self) -> None:
        module = SemanticModule(
            "tests.forward-reference",
            ("return",),
            (
                Operation(
                    "return",
                    "result.return",
                    (Port("value", "i32", source="answer"),),
                    (),
                ),
                Operation(
                    "answer",
                    "const.int",
                    (),
                    (Port("value", "i32", literal=Literal(42)),),
                ),
            ),
        )

        self.assertIs(module, module.validate())

    def test_dependency_cycle_is_rejected(self) -> None:
        module = SemanticModule(
            "tests.cycle",
            ("left",),
            (
                Operation(
                    "left",
                    "arith.add",
                    (
                        Port("value", "i32", source="right"),
                        Port("seed", "i32", literal=Literal(1)),
                    ),
                    (Port("value", "i32"),),
                ),
                Operation(
                    "right",
                    "arith.add",
                    (
                        Port("value", "i32", source="left"),
                        Port("seed", "i32", literal=Literal(1)),
                    ),
                    (Port("value", "i32"),),
                ),
            ),
        )

        with self.assertRaisesRegex(ValueError, "acyclic"):
            module.validate()

    def test_missing_source_remains_fail_closed(self) -> None:
        module = SemanticModule(
            "tests.missing-source",
            ("return",),
            (
                Operation(
                    "return",
                    "result.return",
                    (Port("value", "i32", source="missing"),),
                    (),
                ),
            ),
        )

        with self.assertRaisesRegex(ValueError, "does not exist"):
            module.validate()


if __name__ == "__main__":
    unittest.main()

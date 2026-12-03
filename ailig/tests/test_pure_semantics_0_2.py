from __future__ import annotations

import json
import unittest
from pathlib import Path

from ailig.cir_executor_0_2 import execute_typed_function_body
from ailig.execution_outcome_0_2 import execute_typed_function_body_outcome
from ailig.g_parser import compile_g_0_2


ROOT = Path(__file__).resolve().parents[1]
VECTORS = json.loads(
    (ROOT / "conformance" / "pure_semantics_0_2.json").read_text(encoding="utf-8")
)


class PureSemanticsConformanceTests(unittest.TestCase):
    def test_vector_contract_is_closed_and_ordered(self) -> None:
        self.assertEqual("ailig.pure-semantics-vectors/0.2", VECTORS["schema"])
        identifiers = [case["id"] for case in VECTORS["cases"]]
        self.assertEqual(len(identifiers), len(set(identifiers)))
        self.assertEqual(19, len(identifiers))

    def test_python_runtime_conforms_to_every_normative_vector(self) -> None:
        for case in VECTORS["cases"]:
            with self.subTest(case=case["id"]):
                _, body = compile_g_0_2(case["source"])
                if case["status"] == "failed":
                    outcome = execute_typed_function_body_outcome(body, [])
                    self.assertEqual("failed", outcome["status"])
                    self.assertEqual(case["error"], outcome["failure"]["code"])
                    self.assertIsNone(outcome["receipt"])
                    continue
                receipt = execute_typed_function_body(body, [])
                descriptor = next(
                    descriptor
                    for descriptor in body["interface"]["types"]
                    if descriptor["type_sha256"]
                    == receipt["result"]["type_sha256"]
                )
                self.assertEqual(case["type"], descriptor["type"]["name"])
                self.assertEqual(case["value"], receipt["result"]["value"])
                self.assertEqual(case["trace"], receipt["trace"])
                self.assertEqual([], receipt["effects"])


if __name__ == "__main__":
    unittest.main()

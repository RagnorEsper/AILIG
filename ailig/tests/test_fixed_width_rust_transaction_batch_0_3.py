from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import ailig.fixed_width_integer_conformance_0_3 as conformance


def _minimal_vectors() -> dict:
    return {
        "vectors_sha256": "0" * 64,
        "valid": [
            {"id": "case-u8-valid", "type": "u8", "value": 7},
        ],
        "invalid": [
            {"id": "case-u8-invalid", "type": "u8", "value": 256},
        ],
        "aggregates": [],
        "operations": [
            {
                "id": "case-u8-add",
                "type": "u8",
                "op": "add.checked",
                "left": 7,
                "right": 2,
                "output": "u8",
                "expected_status": "succeeded",
                "expected": 9,
                "expected_failure": None,
            },
        ],
    }


class FixedWidthRustTransactionBatchTests(unittest.TestCase):
    def _evaluate_with_batch(self, batch_transform=lambda transactions: transactions):
        vectors = _minimal_vectors()
        source = conformance._valid_source(vectors)
        source_name = "conformance/fixed_width_integers_0_3.ailig"
        interface, bodies, linked = conformance.compile_g_structured_0_3(source)
        formatted = conformance.format_g_structured_0_3(source)
        source_map = conformance.build_g_structured_source_map_0_3(source, source_name)
        limits = conformance.build_structured_linked_execution_limits_0_3(8, 400, 400, 2048, 2048)
        entrypoints = [case["id"] for case in [*vectors["valid"], *vectors["operations"]]]
        transactions = [
            conformance._transaction_from_precompiled(
                source,
                source_name,
                entrypoint,
                limits,
                interface,
                bodies,
                linked,
                source_map,
            )
            for entrypoint in entrypoints
        ]
        observed_commands: list[str] = []

        def fake_run_json(command: list[str]):
            operation = command[1]
            observed_commands.append(operation)
            if operation == "compile-g-structured-0.3":
                if Path(command[2]).name == "fixed-width.ailig":
                    return 0, {"interface": interface, "bodies": bodies, "linked": linked}
                return 1, None
            if operation == "map-g-structured-0.3":
                return 0, source_map
            if operation == "run-g-structured-transactions-0.3":
                return 0, batch_transform(transactions)
            if operation == "run-g-structured-transaction-0.3":
                raise AssertionError("fixed-width Rust parity must not execute singular transactions")
            raise AssertionError(f"unexpected Rust JSON command: {operation}")

        def fake_subprocess_run(command, **_kwargs):
            self.assertEqual("format-g-structured-0.3", command[1])
            return SimpleNamespace(returncode=0, stdout=formatted, stderr="")

        with patch.object(
            conformance,
            "load_and_validate_fixed_width_integer_vectors_0_3",
            return_value=vectors,
        ), patch.object(
            conformance,
            "_run_json",
            side_effect=fake_run_json,
        ), patch.object(
            conformance.subprocess,
            "run",
            side_effect=fake_subprocess_run,
        ):
            result = conformance.evaluate_fixed_width_integer_conformance_0_3(
                rust_binary=Path(__file__),
            )
        return result, observed_commands

    def test_evaluator_uses_one_full_rust_transaction_batch(self) -> None:
        result, observed_commands = self._evaluate_with_batch()

        self.assertEqual("ready", result["decision"], result["blockers"])
        self.assertTrue(result["rust_parity"], result["blockers"])
        self.assertEqual(1, observed_commands.count("run-g-structured-transactions-0.3"))
        self.assertNotIn("run-g-structured-transaction-0.3", observed_commands)

    def test_evaluator_fails_closed_on_incomplete_transaction_batch(self) -> None:
        result, observed_commands = self._evaluate_with_batch(lambda transactions: transactions[:-1])

        self.assertEqual("blocked", result["decision"])
        self.assertFalse(result["rust_parity"])
        self.assertIn("rust-transaction-batch", result["blockers"])
        self.assertEqual(1, observed_commands.count("run-g-structured-transactions-0.3"))
        self.assertNotIn("run-g-structured-transaction-0.3", observed_commands)


if __name__ == "__main__":
    unittest.main()

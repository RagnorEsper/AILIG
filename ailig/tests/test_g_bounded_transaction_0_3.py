from __future__ import annotations

import unittest
import json
import os
import subprocess
import tempfile
from copy import deepcopy
from pathlib import Path

from ailig.g_bounded_source_map_0_3 import build_g_bounded_source_map_0_3, validate_g_bounded_source_map_0_3
from ailig.g_bounded_transaction_0_3 import run_g_bounded_transaction_0_3, validate_g_bounded_transaction_0_3
from ailig.tests.test_g_bounded_parser_0_3 import CONCAT

ROOT = Path(__file__).resolve().parents[1]
AILIG_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig.exe" if os.name == "nt" else "ailig")


class BoundedGTransaction03Tests(unittest.TestCase):
    def test_source_map_covers_operations_and_exact_utf8_source(self) -> None:
        source_map = build_g_bounded_source_map_0_3(CONCAT, "src/main.ailig")
        self.assertEqual([("joined", 5), ("return", 6)], [(entry["operation"], entry["line"]) for entry in source_map["entries"]])
        validate_g_bounded_source_map_0_3(source_map, CONCAT)
        with self.assertRaisesRegex(ValueError, "mismatch"):
            validate_g_bounded_source_map_0_3(source_map, CONCAT + "\n")

    def test_success_links_source_compilation_and_execution(self) -> None:
        transaction = run_g_bounded_transaction_0_3(CONCAT, "src/main.ailig", "main", ["olá", " mundo"], 32)
        self.assertEqual("succeeded", transaction["status"])
        self.assertEqual("olá mundo", transaction["execution"]["receipt"]["result"]["value"])
        self.assertEqual(transaction["compilation"]["interface"]["module_sha256"], transaction["compilation"]["source_map"]["module_sha256"])

    def test_compile_failure_is_total_and_skips_execution(self) -> None:
        transaction = run_g_bounded_transaction_0_3(CONCAT.replace("ailig 0.3", "ailig 9"), "src/main.ailig", "main", [], 32)
        self.assertEqual("invalid_header", transaction["compilation"]["diagnostic"]["code"])
        self.assertEqual({"status": "skipped", "reason": "compile_failed"}, transaction["execution"])

    def test_unknown_entrypoint_is_distinct_from_compile_failure(self) -> None:
        transaction = run_g_bounded_transaction_0_3(CONCAT, "src/main.ailig", "missing", [], 32)
        self.assertEqual("succeeded", transaction["compilation"]["status"])
        self.assertEqual({"status": "skipped", "reason": "unknown_entrypoint"}, transaction["execution"])

    def test_execution_failure_preserves_successful_compilation(self) -> None:
        transaction = run_g_bounded_transaction_0_3(CONCAT, "src/main.ailig", "main", ["only-one"], 32)
        self.assertEqual("succeeded", transaction["compilation"]["status"])
        self.assertEqual("wrong_arity", transaction["execution"]["failure"]["code"])

    def test_transaction_tampering_is_rejected(self) -> None:
        transaction = run_g_bounded_transaction_0_3(CONCAT, "src/main.ailig", "main", ["a", "b"], 32)
        tampered = deepcopy(transaction); tampered["entrypoint"] = "other"
        with self.assertRaisesRegex(ValueError, "mismatch"):
            validate_g_bounded_transaction_0_3(tampered, CONCAT)

    def test_python_and_rust_transactions_are_identical(self) -> None:
        if not AILIG_BINARY.exists():
            self.skipTest("AILIG binary is not built")
        cases = [
            (CONCAT, "main", ["olá", " mundo"], 32),
            (CONCAT, "main", ["only-one"], 32),
            (CONCAT, "missing", [], 32),
            (CONCAT.replace("ailig 0.3", "ailig 9"), "main", [], 32),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "main.ailig"
            for source, entrypoint, arguments, limit in cases:
                path.write_text(source, encoding="utf-8", newline="")
                process = subprocess.run(
                    [str(AILIG_BINARY), "run-g-bounded-transaction-0.3", str(path), "src/main.ailig", entrypoint, json.dumps(arguments, ensure_ascii=False), str(limit)],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )
                self.assertEqual(0, process.returncode, process.stderr)
                self.assertEqual(run_g_bounded_transaction_0_3(source, "src/main.ailig", entrypoint, arguments, limit), json.loads(process.stdout))


if __name__ == "__main__":
    unittest.main()

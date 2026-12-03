from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.g_structured_transaction_0_3 import run_g_structured_transaction_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3


class RustGStructuredTransactionBatchCliTests(unittest.TestCase):
    def _assert_batch_parity(self, source: str, entrypoints: list[str]) -> list[dict]:
        configured = os.environ.get("AILIG_VALIDATOR_RUST_BIN")
        rust_binary = (
            Path(configured)
            if configured
            else Path(__file__).resolve().parents[1]
            / "validator-rs"
            / "target"
            / "debug"
            / ("ailig.exe" if os.name == "nt" else "ailig")
        )
        self.assertTrue(
            rust_binary.is_file(),
            f"Rust AILIG binary is not built: {rust_binary}",
        )

        source_name = "conformance/batch-transactions.ailig"
        arguments: list[object] = []
        limits = build_structured_linked_execution_limits_0_3(8, 64, 64, 256, 256)
        expected = [
            run_g_structured_transaction_0_3(
                source,
                source_name,
                entrypoint,
                arguments,
                limits,
            )
            for entrypoint in entrypoints
        ]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_path = root / "batch-transactions.ailig"
            entrypoints_path = root / "entrypoints.json"
            arguments_path = root / "arguments.json"
            limits_path = root / "limits.json"
            source_path.write_bytes(source.encode("utf-8"))
            entrypoints_path.write_text(json.dumps(entrypoints), encoding="utf-8")
            arguments_path.write_text(json.dumps(arguments), encoding="utf-8")
            limits_path.write_text(json.dumps(limits), encoding="utf-8")

            singular = []
            for entrypoint in entrypoints:
                process = subprocess.run(
                    [
                        str(rust_binary),
                        "run-g-structured-transaction-0.3",
                        str(source_path),
                        source_name,
                        entrypoint,
                        str(arguments_path),
                        str(limits_path),
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )
                self.assertEqual(0, process.returncode, process.stderr)
                singular.append(json.loads(process.stdout))

            process = subprocess.run(
                [
                    str(rust_binary),
                    "run-g-structured-transactions-0.3",
                    str(source_path),
                    source_name,
                    str(entrypoints_path),
                    str(arguments_path),
                    str(limits_path),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )

        self.assertEqual(expected, singular)
        self.assertEqual(0, process.returncode, process.stderr)
        self.assertEqual(expected, json.loads(process.stdout))
        return expected

    def test_batch_matches_python_and_singular_rust_transactions(self) -> None:
        source = """ailig 0.3
module conformance.batch-transactions
profile pure
export fn divzero() -> i64
  block entry()
    let left:i64 = 7
    let right:i64 = 0
    let value:i64 = i64.div.checked left right
    return value
end
export fn first() -> i64
  block entry()
    let value:i64 = 7
    return value
end
export fn second() -> i64
  block entry()
    let value:i64 = 11
    return value
end
"""
        expected = self._assert_batch_parity(source, ["first", "second", "divzero"])
        self.assertEqual("failed", expected[-1]["status"])
        self.assertEqual("division_by_zero", expected[-1]["execution"]["failure"]["code"])


if __name__ == "__main__":
    unittest.main()

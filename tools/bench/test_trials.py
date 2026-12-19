"""Synthetic controls only. These records never represent model activity."""
import json
from pathlib import Path
import tempfile
import unittest

from ailig.canonical import canonical_hash
from tools.bench.corpus import TASKS
from tools.bench.pilot import HERE
from tools.bench.trials import ARMS, METRICS, aggregate, export, score, validate_records
from tools.m9.evidence import read


def control(index, prompt, statement=None):
    return dict(prompt_sha256=prompt, session_sha256=canonical_hash(["session", index]),
                response_sha256=canonical_hash(["control", index, statement]), statement=statement,
                **dict.fromkeys(METRICS))


def batch(records):
    return dict(schema="ailig.repair-trials/0.1", model="synthetic-test", tokenizer="none", records=records)


class TrialTests(unittest.TestCase):
    def test_partial_usage_and_invalid_records(self):
        rows = [control(i, canonical_hash(i)) for i in range(300)]
        self.assertEqual(300, len(validate_records(batch(rows))))
        rows[0]["output_tokens"] = 0
        totals = aggregate([dict(**row, status="abstained", regressions=None) for row in rows])
        self.assertEqual(totals["metrics"]["output_tokens"], {"available": 1, "total": None})
        for key, value in (("input_tokens", True), ("output_tokens", -1),
                           ("session_sha256", rows[1]["session_sha256"]),
                           ("prompt_sha256", rows[1]["prompt_sha256"]),
                           ("response_sha256", rows[1]["response_sha256"])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_records(batch([{**rows[0], key: value}, *rows[1:]]))

    def test_end_to_end_controls(self):
        changes = read(HERE / "changes.json")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "controls.jsonl"
            export(changes, path)
            requests = [json.loads(line) for line in path.read_bytes().splitlines()]
        self.assertEqual(len(requests), 300)
        records = []
        for i, request in enumerate(requests):
            body = request["prompt"]
            self.assertEqual(request["prompt_sha256"], canonical_hash(body))
            self.assertNotIn("repair_sha256", body)
            self.assertEqual(body["representation"], ARMS[i % 3])
            # Cycle known inverse, invalid edit and abstention across all three arms.
            task = TASKS[i // (25 * len(ARMS))]
            original = (HERE / f"{task}.ailig").read_text().splitlines()[body["target"]["line"] - 1]
            statement = (original.strip(), "not a let", None)[(i + i // 3) % 3]
            records.append(control(i, request["prompt_sha256"], statement))
        result = score(changes, batch(records))
        for summary in result["totals"].values():
            self.assertEqual(summary["regressed_cases"], 0)
            self.assertEqual(sorted(summary["statuses"].values()), [33, 33, 34])
            self.assertEqual(set(summary["statuses"]), {"passed", "abstained", "rejected"})
            self.assertTrue(all(m["total"] is None for m in summary["metrics"].values()))

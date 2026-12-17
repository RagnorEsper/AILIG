import json
import unittest

from ailig import cfg_benchmark_0_5 as bench
from ailig.tests.test_graph_transaction_0_5 import check_native


class FixedRepairBenchmark(unittest.TestCase):
    def test_evidence(self):
        result = bench.benchmark()
        self.assertEqual(result, json.loads(bench.EVIDENCE.read_text(encoding="utf-8")))
        self.assertEqual(result["totals"], {"passed": 2, "abstained": 2, "holdout-failed": 1,
                                            "regressions": 1, "attempts": 7, "rejected": 2,
                                            "example_failures": 2})
        for row in result["tasks"]:
            if row["status"] == "abstained":
                self.assertIsNone(row["after"])
            if row["task"] == "ambiguous":
                self.assertEqual(row["regressions"], [0])
                self.assertEqual(row["attempts"], ["accepted"])

    def test_native_selection_and_verification(self):
        for name, req, held in bench.tasks():
            with self.subTest(task=name):
                self.assertTrue(all(case not in req["cases"] for case in held))
                scope = {tuple(site) for site in req["allowed"]}
                report = bench.cfg.repair(req["snapshots"], req["candidates"], scope, req["cases"])
                check_native(self, req, report)
                check_native(self, dict(req, command="verify_cfg_repair", report=report), report)

    def test_explicit_regression_case_changes_selection(self):
        name, req, held = next(t for t in bench.tasks() if t[0] == "ambiguous")
        req["cases"].append(held[0])
        report = bench.cfg.repair(req["snapshots"], req["candidates"], {bench.SITE}, req["cases"])
        self.assertEqual([r["status"] for r in report["attempts"]], ["example-failed", "accepted"])
        check_native(self, req, report)
        outcomes = bench._evaluate(report["result"]["snapshots"][0], held, report["limits"])
        self.assertTrue(all(row["passed"] for row in outcomes))

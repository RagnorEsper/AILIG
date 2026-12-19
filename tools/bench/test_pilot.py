import unittest

from ailig.canonical import canonical_hash
from tools.bench.corpus import MAX, batch_case, expected, vectors
from tools.bench.pilot import App, CORPUS, REFERENCE, ROOT, TREE, check_output, run, summarize
from tools.bench.verify import verify
from tools.m9.evidence import read
from tools.bench.programs import run as scalar


class PilotTests(unittest.TestCase):
    def test_oracles(self):
        self.assertEqual(2576, expected("expr", b"12+34*56", 0))
        self.assertEqual(MAX, expected("expr", b"00-01+00", 0))
        self.assertEqual(128, expected("rle", bytes(8), 0))
        self.assertEqual(0x2023_3211, expected("rle", bytes([0, 0, 3, 3, 2, 2, 2, 1]), 0))
        self.assertEqual(0, expected("store", bytes(range(248, 256)), MAX))
        self.assertEqual(MAX - 7, expected("vm", bytes([7] * 8), 0))

    def test_invalid_vectors(self):
        for task, word, state in (("expr", b"10/20*01", 0), ("rle", bytes([16] * 8), 0),
                                  ("rle", bytes(8), 1), ("vm", bytes(7), 0),
                                  ("store", bytes(8), True), ("store", bytes(8), MAX + 1)):
            with self.assertRaises(ValueError):
                expected(task, word, state)

    def test_corpus_and_all_symbols(self):
        cases = vectors()
        self.assertEqual(canonical_hash(cases), CORPUS)
        for task, inputs in cases.items():
            self.assertEqual(len({case["data_hex"] for case in inputs}), 16)
            for case in inputs:
                word = int.from_bytes(bytes.fromhex(case["data_hex"]), "little")
                self.assertEqual(scalar(task, word, case["initial"]), case["expected"])
            self.assertEqual(len(batch_case(task, inputs, 128)["data_hex"]), 2048)
        for value in range(256):
            raw = bytes([value] * 8)
            for task in ("vm", "store"):
                self.assertEqual(scalar(task, int.from_bytes(raw, "little"), MAX), expected(task, raw, MAX))

    def test_wrong_outputs_or_identity(self):
        app = App(None, "artifact", "u64", "u64")
        with self.assertRaises(ValueError):
            check_output("python", b"true", 1, app)
        with self.assertRaises(ValueError):
            check_output("ailig", b'{"status":"succeeded","artifact_sha256":"other","value":1}', 1, app)

    def test_measurement_controls(self):
        for invalid in (True, 2, -1, 101):
            with self.assertRaises(ValueError):
                run(invalid)
        samples = [dict(wall_ns=t, cpu_us=0, peak_rss_kib=None) for t in (9, 1, 5)]
        summary = summarize(samples)
        self.assertEqual(5, summary["median_wall_ns"])
        self.assertIsNone(summary["max_rss_kib"])
        for bad in (-1, 0, True):
            with self.assertRaises(ValueError):
                summarize([dict(samples[0], wall_ns=bad)])

    def test_archived_report_rejects_altered_measurements_and_coercion(self):
        report = read(ROOT / "docs/benchmarks/pilot-linux.json")
        verify(report)
        ref = read(ROOT / "docs/benchmarks/reference.json")
        self.assertEqual(ref["reference"], REFERENCE)
        self.assertEqual(ref["ailig_tree"], TREE)
        self.assertEqual(ref["pilot_sha256"], canonical_hash(report))
        self.assertEqual(report["samples"], 7)
        runs = ref["workflow_runs"]
        self.assertEqual(len(runs), 9)
        self.assertEqual(len({r["id"] for r in runs}), 9)
        self.assertEqual(len({r["name"] for r in runs}), 9)
        for workflow in runs:
            self.assertEqual(workflow["conclusion"], "success")
            self.assertEqual(workflow["url"], f"https://github.com/RagnorEsper/AILIG/actions/runs/{workflow['id']}")
        expr = report["results"]["expr"]["1"]
        stats = expr["measurements"]["ailig"]
        stats["median_wall_ns"] += 1
        with self.assertRaisesRegex(ValueError, "metrics"):
            verify(report)
        stats["median_wall_ns"] -= 1
        expr["cases"][0]["outputs"]["rust"] = True
        with self.assertRaisesRegex(ValueError, "result"):
            verify(report)

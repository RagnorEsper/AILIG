"""Controls for the sealed trial. Replaying the full suite also requires the Rust CLI."""
import unittest

from ailig.canonical import canonical_bytes, canonical_hash
from ailig.memory_json_0_4 import equal
from tools.m9.evidence import read
from tools.novel.tasks import ARMS, DOCS, MAX, answer_path, consistent, prompts, seal
from tools.novel.tokens import render
from tools.novel.vectors import oracle


class TrialControls(unittest.TestCase):
    def test_sealed_prompts_and_first_files(self):
        seed = (DOCS / "seed.txt").read_text().strip()
        commitment = read(DOCS / "commitment.json")
        self.assertTrue(equal(seal(seed), commitment))
        altered = f"{int(seed, 16) ^ 1:064x}"
        self.assertNotEqual(commitment["prompts"]["P12"], seal(altered)["prompts"]["P12"])
        tasks = prompts(seed)
        self.assertEqual(len(tasks), 30)
        self.assertEqual((DOCS / "prompts.jsonl").read_bytes().splitlines(),
                         [canonical_bytes(task) for task in tasks.values()])
        self.assertEqual(len(set(commitment["prompts"].values())), 30)
        self.assertEqual({answer_path(name) for name in tasks}, set((DOCS / "first").iterdir()))
        for task in tasks.values():
            self.assertEqual(canonical_hash(task), commitment["prompts"][task["id"]])

    def test_ambiguity_and_overflow(self):
        self.assertEqual(set(consistent([[14, 25, 350], [12, 5, 60]])), {"mul.wrapping", "mul.saturating"})
        self.assertEqual(consistent([[14, 25, 350], [MAX, 2, MAX - 1]]), ["mul.wrapping"])
        self.assertEqual(consistent([[14, 25, 350], [MAX, 2, MAX]]), ["mul.saturating"])
        self.assertEqual(consistent([[14, 25, 351]]), [])

    def test_oracle_boundaries(self):
        self.assertEqual(oracle("G1", [MAX, 0, MAX]), MAX)
        self.assertEqual(oracle("G2", [MAX, MAX - 1]), MAX - 1)
        self.assertEqual(oracle("G2", [2, 1]), 2)
        self.assertEqual(oracle("G3", [0, 63, MAX, MAX]), 1 << 63)
        self.assertEqual(oracle("G3", [7, MAX, 0, MAX]), 7)
        self.assertEqual(oracle("G4", [0x100FF00FF, 0x02020202]), 0x02FF02FF)
        self.assertEqual(oracle("G5", [4, 0xBFBF8FF4]), 0x10FFFF)
        for length, word in [(2, 0x80C0), (3, 0x80A0ED), (1, 0x0141), (4, 0x808090F4), (0, 0)]:
            self.assertEqual(oracle("G5", [length, word]), 0x110000)
        self.assertEqual(oracle("G6", [[1] * 16]), 7)
        self.assertEqual(oracle("G6", [[1] * 4 + [MAX] * 4 + [1] * 8]), MAX)

    def test_paired_renderings_keep_examples(self):
        import json
        seed = (DOCS / "seed.txt").read_text().strip()
        for name, task in prompts(seed).items():
            if not name.startswith("R"):
                continue
            for arm in ARMS:
                version = json.loads(render(task, arm))
                self.assertEqual(version["representation"], arm)
                self.assertEqual(version["examples"], task["examples"])
                self.assertEqual(version["instruction"], task["instruction"])
                self.assertEqual(version["id"], name)

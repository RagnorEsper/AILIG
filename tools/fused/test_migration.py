import tempfile
import unittest
from pathlib import Path

from tools.fused.migration import (MAX, NAMES, ROOT, export, expose, migrate,
                                   revision, sources, suite)


class MigrationTests(unittest.TestCase):
    def test_scope(self):
        before = revision(100)
        self.assertEqual(sources(0), before)
        for stage in range(1, 12):
            after = sources(stage)
            changed = {k for k in after if after[k] != before[k]}
            self.assertEqual(changed, {ROOT, *NAMES[stage-1:stage]})
            before = after

    def test_invalid_transition(self):
        for stage in (-1, 12):
            with self.assertRaises(ValueError):
                sources(stage)
        state = sources(9)
        with self.assertRaises(ValueError):
            expose(state[ROOT])
        with self.assertRaises(ValueError):
            migrate(state[ROOT], NAMES[0], state[NAMES[0]])

    def test_masks(self):
        cases = suite(11, [([5, 1, 2, 3], 255)])
        self.assertEqual([value for _, value in cases], [255, 0, 170, MAX, MAX])
        self.assertEqual(cases[1][0], [5, 0, 1, 2, 3])

    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "final"
            export(11, dest)
            self.assertEqual({p.stem: p.read_text() for p in dest.iterdir()}, sources(11))
            with self.assertRaises(FileExistsError):
                export(0, dest)

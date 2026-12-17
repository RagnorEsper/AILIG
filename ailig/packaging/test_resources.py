import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from ailig.packaging.resources import compare, ledger, measure


@unittest.skipUnless(sys.platform == 'linux', 'requires Linux wait4')
class Measurements(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.helper = Path(tmp.name) / 'measure'
        subprocess.run(['cc', Path(__file__).with_name('measure_linux.c'), '-o', self.helper], check=True)

    def test_excludes_warmup_and_validates_every_run(self):
        outputs = []
        result = measure(self.helper, ['/bin/echo', '42'],
                         lambda b: outputs.append(b) is None, repeats=3)
        self.assertEqual(outputs, [b'42\n'] * 4)
        self.assertEqual(len(result['samples']), 3)
        self.assertGreater(result['median_wall_ns'], 0)

    def test_wrong_result_and_exit_are_rejected(self):
        with self.assertRaises(ValueError):
            measure(self.helper, ['/bin/true'], lambda b: False)
        with self.assertRaises(ValueError):
            measure(self.helper, ['/bin/false'], lambda b: True)


class LedgerTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[2] / 'docs/m9'
        self.base = json.loads((root / 'ledger-base.json').read_bytes())
        self.current = json.loads((root / 'ledger-current.json').read_bytes())

    def test_reproduce_comparison(self):
        self.assertEqual(compare(self.base, self.current), self.current['comparison'])
        for n, expected in [(8, 34), (32, 38), (64, 37)]:
            source, result = ledger(n)
            self.assertEqual(result, expected)
            self.assertEqual(source.count(b'  block '), 3 * n + 2)
            self.assertEqual(self.base['ledger'][str(n)]['artifact_sha256'],
                             self.current['ledger'][str(n)]['artifact_sha256'])

    def test_reject_different_environment(self):
        self.current['kernel'] = 'other'
        with self.assertRaisesRegex(ValueError, 'incompatible'):
            compare(self.base, self.current)

    def test_reject_different_program(self):
        self.current['ledger']['32']['source_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'workload'):
            compare(self.base, self.current)

    def test_reject_modified_summary_or_incomplete_run(self):
        sample = self.base['ledger']['64']['measurements']['build']
        sample['median_wall_ns'] += 1
        with self.assertRaisesRegex(ValueError, 'inconsistent'):
            compare(self.base, self.current)
        sample['samples'].pop()
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            compare(self.base, self.current)

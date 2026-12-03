"""Accepted sources remain accepted after formatting at the source-size boundary."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from ailig import g_profile_0_4 as frontend
from ailig.source_alias_0_4 import compact


BIN = Path(__file__).parents[1] / "validator-rs/target/debug" / (
    "ailig-validator.exe" if os.name == "nt" else "ailig-validator")


class SourceProjectionBudgetTests(unittest.TestCase):
    def roundtrip(self, source):
        original = frontend.compile(source)
        formatted = frontend.format(source)
        self.assertLessEqual(len(formatted.encode("utf-8")), 1048576)
        self.assertEqual(original, frontend.compile(formatted))
        self.assertEqual(formatted, frontend.format(formatted))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.ailig"
            path.write_bytes(source.encode("utf-8"))
            result = subprocess.run([str(BIN), "format-g-profile-0.4", str(path)],
                                    capture_output=True, timeout=180)
        self.assertEqual(0, result.returncode, result.stderr.decode())
        self.assertEqual(formatted.encode("utf-8"), result.stdout)

    def test_large_alias_expansion_retains_compact_alias_spelling(self):
        body = 'record<' + ','.join(f'f{i:04d}:bool' for i in range(600)) + '>'
        source = 'ailig 0.4\nmodule alias.size\nprofile pure\n'
        source += ''.join(f'alias a{i:02d} = {body}\n' for i in range(64))
        for i in range(40):
            source += ('export ' if i == 0 else '') + (
                f'fn f{i:04d}(value:a00) -> a00\n'
                '  block entry(value:a00)\n    return value\nend\n')
        self.roundtrip(source)

    def test_exact_limit_source_without_final_newline(self):
        prefix = ('ailig 0.4\nmodule literal.size\nprofile pure\n'
                  'export fn main() -> string<1048576>\nblock entry()\n'
                  'let answer:string<1048576> = "')
        suffix = '"\nreturn answer\nend'
        source = prefix + 'a' * (1048576-len(prefix)-len(suffix)) + suffix
        self.assertEqual(1048576, len(source))
        self.roundtrip(source)

    def test_compact_projection_keeps_epoch_before_sorted_aliases(self):
        source = ('ailig 0.4\nmodule compact.order\nprofile pure\n'
                  'epoch predicate step state value fuel 2\n'
                  'alias z = u64\nalias a = bool\n# comment\n'
                  'export fn step(value:z) -> z\n  block entry(value:z)\n'
                  '    return value\nend\n')
        result = compact(source)
        self.assertLess(result.index('epoch '), result.index('alias a'))
        self.assertLess(result.index('alias a'), result.index('alias z'))
        self.assertEqual(result, compact(result))

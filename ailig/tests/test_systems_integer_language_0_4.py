"""Differential execution and source coverage of the experimental integer family."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from ailig import systems_integer_0_4 as ext
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3, format_g_structured_0_3
from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.g_bounded_transaction_0_3 import run_g_bounded_transaction_0_3
from ailig.g_structured_transaction_0_3 import run_g_structured_transaction_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.validator import ValidationError, canonical_bytes

ROOT = Path(__file__).parents[1]
BIN = ROOT / 'validator-rs/target/debug' / ('ailig-validator.exe' if os.name == 'nt' else 'ailig-validator')


class SystemsIntegerLanguageTests(unittest.TestCase):
    def test_boundary_corpus_matches_independent_rust(self):
        self.assertTrue(BIN.is_file(), 'Rust conformance binary required')
        cases = []
        for op in sorted(ext.OPERATIONS):
            incoming, _ = ext.types(op)
            kind = incoming[0]['name']
            lo, hi = ext.bounds(kind)
            lefts = sorted({lo, hi, 0, 1, -1 if lo < 0 else 0})
            if len(incoming) == 1:
                rights = [None]
            elif op.endswith(('.shl', '.shr')):
                rights = [0, int(kind[1:])-1, int(kind[1:]), -1, True]
            else:
                rights = sorted({lo, hi, 0, 1, -1 if lo < 0 else 0})
            for a in lefts:
                for b in rights:
                    cases.append({'op': op, 'left': a, 'right': b})
            cases.append({'op': op, 'left': True, 'right': 1})
        for start in range(0, len(cases), 4096):
            chunk = cases[start:start+4096]
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory)/'cases.json'
                path.write_bytes(canonical_bytes(chunk))
                p = subprocess.run([str(BIN), 'systems-integer-cases-0.4', str(path)], capture_output=True, timeout=60)
            self.assertEqual(0, p.returncode, p.stderr.decode())
            results = json.loads(p.stdout)
            self.assertEqual(len(chunk), len(results))
            for c, actual in zip(chunk, results, strict=True):
                with self.subTest(case=c):
                    kind, suffix = c['op'].split('.', 1)
                    try:
                        expected = ext.evaluate(kind, suffix, c['left'], c['right'])
                    except ValidationError:
                        self.assertIn('error', actual)
                    else:
                        self.assertEqual({'value': expected}, actual)

    def source_width(self, kind):
        self.assertTrue(BIN.is_file(), 'Rust conformance binary required')
        limits = build_structured_linked_execution_limits_0_3(8, 100, 100, 128, 1024)
        for op in sorted(o for o in ext.OPERATIONS if o.startswith(kind+'.')):
            incoming, out = ext.types(op)
            parameters = 'a:'+kind + (',b:'+incoming[1]['name'] if len(incoming)==2 else '')
            expression = op+' a'+(' b' if len(incoming)==2 else '')
            source = f'ailig 0.3\nmodule systems.integer\nprofile pure\nexport fn main({parameters}) -> {out["name"]}\n  block entry({parameters})\n    let answer:{out["name"]} = {expression}\n    return answer\nend\n'
            interface, _, _ = compile_g_structured_0_3(source)
            self.assertEqual(compile_g_structured_0_3(source), compile_g_structured_0_3(format_g_structured_0_3(source)))
            ids = {v['type']['name']: v['type_sha256'] for v in interface['types'] if v['type'].get('kind')=='primitive'}
            args = [{'type_sha256':ids[n['name']], 'value':1} for n in incoming]
            py = run_g_structured_transaction_0_3(source, 'm1', 'main', args, limits)
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory)/'source.ailig'
                path.write_text(source, encoding='utf-8', newline='\n')
                p = subprocess.run([str(BIN), 'run-g-structured-transaction-0.3', str(path), 'm1', 'main', json.dumps(args), json.dumps(limits)], capture_output=True, timeout=30)
            with self.subTest(op=op):
                self.assertEqual('succeeded', py['status'], py)
                self.assertEqual(0, p.returncode, p.stderr.decode())
                self.assertEqual(canonical_bytes(py), canonical_bytes(json.loads(p.stdout)))
            bounded = source.replace('  block entry('+parameters+')\n', '')
            py_bounded = run_g_bounded_transaction_0_3(bounded, 'm1', 'main', [1]*len(incoming), 1024)
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory)/'bounded.ailig'
                path.write_text(bounded, encoding='utf-8', newline='\n')
                p = subprocess.run([str(BIN), 'run-g-bounded-transaction-0.3', str(path), 'm1', 'main', json.dumps([1]*len(incoming)), '1024'], capture_output=True, timeout=30)
            with self.subTest(op=op, surface='bounded'):
                self.assertEqual('succeeded', py_bounded['status'], py_bounded)
                self.assertEqual(0, p.returncode, p.stderr.decode())
                self.assertEqual(canonical_bytes(py_bounded), canonical_bytes(json.loads(p.stdout)))

    def test_wrong_shift_operand_and_cast_result_types_rejected(self):
        for expression, output in [('u8.shl a a','u8'),('u8.to-i8.checked a','u8')]:
            source=f'ailig 0.3\nmodule invalid\nprofile pure\nexport fn main(a:u8) -> {output}\n  block entry(a:u8)\n    let answer:{output} = {expression}\n    return answer\nend\n'
            with self.assertRaises(BoundedSyntaxError): compile_g_structured_0_3(source)


def _width_test(kind):
    def test(self): self.source_width(kind)
    return test


for _kind in ext.KINDS:
    setattr(SystemsIntegerLanguageTests, 'test_source_'+_kind, _width_test(_kind))

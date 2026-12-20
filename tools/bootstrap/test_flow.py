"""Replay jump and branch terminators with block signatures and local symbols."""
from pathlib import Path
import tempfile
import unittest

from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from tools.bootstrap import test_signature
from tools.novel.evaluate import ROOT, compile_both, execute_both

BAD = test_signature.BAD


class FlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_signature.SignatureTests.setUpClass()
        cls.addClassCleanup(test_signature.SignatureTests.doClassCleanups)
        cls.reader = test_signature.SignatureTests()
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name)
        cls.artifact = compile_both(cls.path, (ROOT/"bootstrap/flow.ailig").read_text())

    def signature(self, params):
        parsed = self.reader.parse(f"fn f({params}) -> u8".encode())
        self.assertNotEqual(parsed, BAD)
        return {name: width*16+kind for name, (width, kind) in parsed[0]}

    def step(self, event, expected, state, word):
        out = execute_both(self.path, self.artifact, [event, expected, state, word])
        self.assertEqual(out["status"], "succeeded")
        return out["receipt"]["result"]["value"]

    def validate(self, line, symbols, targets):
        tokens = self.reader.scanner.scan(line.encode())
        if not isinstance(tokens, list):
            return False
        return self.validate_tokens(tokens, symbols, targets, [])

    def validate_tokens(self, tokens, symbols, targets, edges):
        state = 0
        params = iter(())
        expected = BAD
        for event, raw in tokens:
            phase = state & 15
            word = int.from_bytes(raw, "little") if len(raw) <= 8 else 0
            reference = expected
            if phase == 1:
                reference = symbols.get(raw, BAD)
            elif phase in (3, 4, 5):
                reference, types = targets.get(raw, (0, ()))
                edges.append(raw)
                params = iter(types)
                expected = next(params, BAD)
            elif phase in (7, 8) and event == 1:
                word = symbols.get(raw, BAD)
                expected = next(params, BAD)
            state = self.step(event, reference, state, word)
            if state == BAD:
                return False
        return self.step(5, BAD, state, 0) == 0

    def test_edges(self):
        params = "a:u8,b:bool,c:i8"
        symbols = self.signature(params)
        blocks = {
            "first.long": ("v:u8,w:bool", "    return v"),
            "second.long": ("", "    let n:u8 = 0\n    return n"),
        }
        targets = {name.encode(): (i, list(self.signature(args).values()))
                   for i, (name, (args, _)) in enumerate(blocks.items(), 1)}
        cases = [
            ("jump first.long(a,b)", True),
            ("jump second.long()", True),
            ("jump first.long(a)", False),
            ("jump first.long(a,b,c)", False),
            ("jump first.long(b,a)", False),
            ("jump first.long(c,b)", False),
            ("jump first.long(missing,b)", False),
            ("jump second.long(missing)", False),
            ("jump absent()", False),
            ("branch b then first.long(a,b) else second.long()", True),
            ("branch b then second.long() else first.long(a,b)", True),
            ("branch a then first.long(a,b) else second.long()", False),
            ("branch missing then first.long(a,b) else second.long()", False),
            ("branch b then second.long() else second.long()", False),
            ("branch b then first.long(a,b) else absent()", False),
            ("branch b then second.long() else first.long(c,b)", False),
            ("branch b then first.long(a) else second.long()", False),
        ]
        for line, expected in cases:
            with self.subTest(line=line):
                source = ["ailig 0.3", "module test", "profile pure",
                           f"export fn f({params}) -> u8", f"  block entry({params})", "    "+line]
                for name, (args, body) in blocks.items():
                    if name+"(" in line:
                        source.extend([f"  block {name}({args})", body])
                try:
                    compile_g_structured_0_3("\n".join(source+["end", ""]))
                except (ValueError, BoundedSyntaxError):
                    accepted = False
                else:
                    accepted = True
                self.assertEqual(accepted, expected)
                self.assertEqual(self.validate(line, symbols, targets), expected)

    def test_incomplete(self):
        for line in ["jump", "jump t", "jump t(", "jump t() extra", "jump t(,)",
                     "branch b then t()", "branch b t() else u()", "branch b then t() else"]:
            self.assertFalse(self.validate(line, {b"b":3}, {b"t":(1, []), b"u":(2, [])}), line)

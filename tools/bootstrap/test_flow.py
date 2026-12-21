"""Replay jump and branch terminators with block signatures and local symbols."""
from pathlib import Path
import tempfile
import unittest

from tools.bootstrap import driver

from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from tools.bootstrap import test_signature
from tools.novel.evaluate import ROOT, compile_both, execute_both

BAD = test_signature.BAD


class FlowTests(unittest.TestCase, driver.Flow):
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

    def test_operand_dispatch(self):
        for event, phase, expected in (
            (1, 0, 0), (1, 1, 1), (1, 2, 0), (1, 3, 2), (1, 4, 2),
            (1, 5, 2), (1, 6, 0), (1, 7, 3), (1, 8, 3), (3, 8, 0), (1, 9, 0),
        ):
            with self.subTest(event=event, phase=phase):
                self.assertEqual(self.step(32, event, 0x100 | phase, 0), expected)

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

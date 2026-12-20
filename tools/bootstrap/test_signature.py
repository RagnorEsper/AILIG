"""Drive the signature parser with scanner events, retaining full parameter names."""
from itertools import zip_longest
from pathlib import Path
import tempfile
import unittest

from tools.bootstrap import test_scan
from tools.novel.evaluate import ROOT, compile_both, execute_both

BAD = (1 << 64) - 1


class SignatureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name)
        cls.scanner = test_scan.ScanTests()
        cls.scanner.path = cls.path/"scan"
        cls.scanner.path.mkdir()
        cls.scanner.artifact = compile_both(cls.scanner.path,
            (ROOT/"bootstrap/lexeme.ailig").read_text(), entrypoint="scan")
        cls.artifact = compile_both(cls.path, (ROOT/"bootstrap/declaration.ailig").read_text(),
                                    entrypoint="signature")

    def step(self, state, event, word):
        outcome = execute_both(self.path, self.artifact, [event, state, word])
        self.assertEqual(outcome["status"], "succeeded")
        return outcome["receipt"]["result"]["value"]

    def parse(self, source):
        tokens = self.scanner.scan(source)
        if not isinstance(tokens, list):
            return BAD
        return self.parse_tokens(tokens)

    def parse_tokens(self, tokens):
        state = 0
        previous = b""
        params = []
        for event, raw in tokens:
            phase = state & 15
            if event == 1 and phase in (4, 5):
                for a, b in zip_longest(previous, raw, fillvalue=0) if previous else ():
                    state = self.step(state, 9, a*256+b)
                    if state == BAD:
                        return BAD
                previous = raw
            words = raw if event == 2 else [int.from_bytes(raw, "little") if len(raw) <= 8 else 0]
            for i, word in enumerate(words):
                state = self.step(state, 8 if i else event, word)
                if state == BAD:
                    return BAD
                if state & 15 == 8:
                    params.append((previous, divmod(state >> 8, 16)))
        result = self.step(state, 5, 0)
        if result == BAD:
            return BAD
        return params, divmod(result, 16)

    def test_headers(self):
        self.assertEqual(self.parse(b"fn f() -> bool"), ([], (0,3)))
        self.assertEqual(self.parse(b"export fn test(a:char,ab:i128,z:bytes<12>) -> string<3>"),
                         ([(b"a",(4,1)), (b"ab",(128,5)), (b"z",(12,2))], (3,0)))
        self.assertEqual(self.parse(b"fn f(long.name.a:f32,long.name.b:u64) -> f64"),
                         ([(b"long.name.a",(32,7)), (b"long.name.b",(64,4))], (64,7)))

    def test_invalid(self):
        for source in [b"fn f(a:u8,a:u8) -> bool", b"fn f(z:u8,a:u8) -> bool",
                       b"fn f(ab:u8,a:u8) -> bool", b"fn f(a:u8,) -> bool",
                       b"fn f(x:u7) -> bool", b"fn f(a u8) -> char",
                       b"fn f() -> bytes<1048577>", b"fn f() -> string<>",
                       b"fn f() bool", b"fn f() ->", b"fn f() -> u8 u8",
                       b"export export fn f() -> bool", b"fn () -> u32"]:
            self.assertEqual(self.parse(source), BAD, source)

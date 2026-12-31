"""Drive the signature parser with scanner events, retaining full parameter names."""
from pathlib import Path
import tempfile
import unittest

from tools.bootstrap import driver

from tools.bootstrap import test_scan
from tools.novel.evaluate import ROOT, compile_both, execute_both

BAD = (1 << 64) - 1


class SignatureTests(unittest.TestCase, driver.Signature):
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

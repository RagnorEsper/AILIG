"""Feed scanner events into the declaration parser, then validate the payload."""
from pathlib import Path
import tempfile
import unittest

from tools.bootstrap import test_scan
from tools.novel.evaluate import ROOT, compile_both, execute_both

BAD = (1 << 64) - 1


class DeclarationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modules = {}
        for name in ("lexeme", "declaration", "value"):
            tmp = tempfile.TemporaryDirectory()
            cls.addClassCleanup(tmp.cleanup)
            path = Path(tmp.name)
            src = (ROOT/"bootstrap"/(name+".ailig")).read_text()
            entry = "scan" if name == "lexeme" else "main"
            cls.modules[name] = path, compile_both(path, src, entrypoint=entry)

    def run_module(self, name, *args):
        result = execute_both(*self.modules[name], args)
        self.assertEqual(result["status"], "succeeded")
        return result["receipt"]["result"]["value"]

    def parse(self, source):
        scanner = test_scan.ScanTests()
        scanner.path, scanner.artifact = self.modules["lexeme"]
        tokens = scanner.scan(source)
        if not isinstance(tokens, list):
            return BAD
        return self.parse_tokens(tokens)

    def parse_tokens(self, tokens):
        state = 0
        payload = None
        for event, raw in tokens:
            if event == 6:
                payload = raw[1:-1]
            words = raw if event == 2 else [int.from_bytes(raw, "little") if len(raw) <= 8 else 0]
            for index, word in enumerate(words):
                state = self.run_module("declaration", 8 if index else event, state, word)
                if state == BAD:
                    return BAD
        descriptor = self.run_module("declaration", 5, state, 0)
        if descriptor == BAD:
            return BAD
        capacity, kind = divmod(descriptor, 16)
        if kind >= 3:
            return kind, capacity
        state = 0
        for byte in (*payload, 256):
            state = self.run_module("value", byte, capacity, kind, state)
            if state == BAD:
                return BAD
        return kind, capacity, state

    def test_inferred_descriptor(self):
        for source, expected in [
            (br'let x:char = char"\u20AC"', (1,4,3)),
            (b'let payload:bytes<2> = bytes"-_8"', (2,2,2)),
            ('let long.name:string<12> = "ação"'.encode(), (0,12,6)),
            (b'let x:bytes<0> = bytes""', (2,0,0)),
            (b'let x:string<1048576> = ""', (0,1048576,0))
        ]:
            self.assertEqual(self.parse(source), expected, source)

    def test_invalid(self):
        for source in [
            b'var x:char = char"a"', b'let x:char = "a"', b'let x:char = char"ab"',
            b'let x:bytes<1> = char"a"', b'let x:bytes<1> = bytes"AB"',
            b'let x:bytes<1> = bytes"AAAA"', b'let x:string<1> = "ab"',
            b'let x:string<> = ""', b'let x:string<-1> = ""',
            b'let x:string<1048577> = ""', b'let x:string<1 2> = ""',
            b'let x:char = char"x" y', b'let x:char =', b'let x:u64 = "1"'
        ]:
            self.assertEqual(self.parse(source), BAD, source)

    def test_scalars(self):
        for source, result in [
            (b"let flag:bool = true", (3,0)), (b"let b:bool = false", (3,0)),
            (b"let x:i8 = -128", (6,8)), (b"let x:i16 = 0", (5,16)),
            (b"let x:u32 = 99", (4,32)), (b"let x:u8 = -1", BAD),
            (b"let x:i8 = 128", BAD), (b"let x:bool = 1", BAD),
            (b"let x:u16 = true", BAD), (b"let x:bool = true false", BAD),
            (b"let x:i32 = 1 2", BAD), (b"let x:u7 = 1", BAD)
        ]:
            self.assertEqual(self.parse(source), result, source)

    def test_integer_limits(self):
        from ailig.typed_function_body_0_3 import INTEGER_BOUNDS
        for name, (lo, hi) in INTEGER_BOUNDS.items():
            prefix = [(1,b"let"), (1,b"x"), (3,b":"), (1,name.encode()), (3,b"=")]
            for value in (lo-1, lo, hi, hi+1):
                kind = 4 if name[0] == "u" else 6 if value < 0 else 5
                expected = (kind, int(name[1:])) if lo <= value <= hi else BAD
                with self.subTest(name=name, value=value):
                    self.assertEqual(self.parse_tokens(prefix+[(2,str(value).encode())]), expected)

    def test_malformed_scalar_tokens(self):
        prefix = [(1,b"let"), (1,b"x"), (3,b":"), (1,b"i64"), (3,b"=")]
        for raw in (b"-", b"-0", b"01", b"0x1", b"+1", b"--1", b"18446744073709551615"):
            self.assertEqual(self.parse_tokens(prefix+[(2,raw)]), BAD, raw)

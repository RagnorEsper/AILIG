"""Check complete literal payloads with both AILIG implementations."""
import tempfile
from pathlib import Path
import unittest

from tools.novel.evaluate import ROOT, compile_both, execute_both

BAD = (1 << 64) - 1


class ValueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name)
        cls.artifact = compile_both(cls.path, (ROOT/"bootstrap/value.ailig").read_text())

    def check(self, data, kind, capacity, expected):
        state = 0
        for byte in (*data, 256):
            result = execute_both(self.path, self.artifact, [byte, capacity, kind, state])
            self.assertEqual(result["status"], "succeeded")
            state = result["receipt"]["result"]["value"]
            if state == BAD:
                break
        self.assertEqual(state, expected, (data, kind, capacity))

    def test_bytes(self):
        for data, size in [(b"",0), (b"AA",1), (b"_w",1), (b"-_8",2), (b"Zm9v",3),
                           (b"Zm9vYg",4)]:
            self.check(data, 2, size, size)
        for data in [b"A", b"AB", b"AA_", b"AA==", b"+w", b"/w", b"AA "]:
            self.check(data, 2, 4, BAD)
        self.check(b"Zm9v", 2, 2, BAD)

    def test_utf8(self):
        for cp in (32, 127, 128, 2047, 2048, 0xd7ff, 0xe000, 65535, 65536, 0x10ffff):
            data = chr(cp).encode()
            self.check(data, 1, 4, len(data))
        for raw in ("80", "c080", "c2", "c27f", "e09f80", "eda080", "f08fbfbf",
                    "f4908080", "f5808080", "ff", "00", "22"):
            self.check(bytes.fromhex(raw), 0, 10, BAD)

    def test_escapes(self):
        for data, size in [(br'\n',1), (br'\u007F',1), (br'\u0080',2),
                           (br'\u07FF',2), (br'\u0800',3), (br'\uD7ff',3),
                           (br'\uD800\udc00',4), (br'\udbff\uDFFF',4)]:
            self.check(data, 1, 4, size)
        for data in [b"", b"ab", br'\u0000x', br'\uDC00', br'\uD800',
                     br'\ud800\u0000', br'\x', br'\u0G12']:
            self.check(data, 1, 4, BAD)
        self.check(b"", 0, 0, 0)
        self.check(br'a\u20ac', 0, 4, 4)
        self.check(br'a\u20ac', 0, 3, BAD)

    def test_scanned_values(self):
        from tools.bootstrap.test_scan import ScanTests
        with tempfile.TemporaryDirectory() as tmp:
            scanner = ScanTests()
            scanner.path = Path(tmp)
            scanner.artifact = compile_both(scanner.path, (ROOT/"bootstrap/lexeme.ailig").read_text(),
                                            entrypoint="scan")
            for literal, kind, limit, expected in [
                (br'char"\ud83d\ude00"', 1, 4, 4), (b'char"xy"', 1, 4, BAD),
                (b'bytes"AA"', 2, 1, 1), (b'bytes"AB"', 2, 1, BAD),
                (b'"\xed\xa0\x80"', 0, 3, BAD), (b'"abc"', 0, 3, 3)
            ]:
                tokens = scanner.scan(literal)
                self.assertEqual(tokens[-1][0], 6)
                self.check(tokens[-1][1][1:-1], kind, limit, expected)

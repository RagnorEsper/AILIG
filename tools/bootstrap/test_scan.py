"""Drive the byte protocol without classifying source characters in Python."""
from pathlib import Path
import tempfile
import unittest

from tools.novel.evaluate import ROOT, compile_both, execute_both


class ScanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name)
        cls.artifact = compile_both(cls.path, (ROOT/"bootstrap/lexeme.ailig").read_text(),
                                    entrypoint="scan")

    def step(self, byte, pos, state):
        result = execute_both(self.path, self.artifact, [byte, pos, state])
        self.assertEqual(result["status"], "succeeded")
        return result["receipt"]["result"]["value"]

    def scan(self, data, state=0):
        pos = start = 0
        tokens = []
        for _ in range(2*len(data)+2):
            byte = data[pos] if pos < len(data) else 256
            result = self.step(byte, pos, state)
            self.assertEqual(result >> 16, pos)
            state = result & 255
            event = result >> 8 & 255
            if state > 98 and state != 104 and not (110 <= state <= 115 or 120 <= state <= 129):
                return state, pos
            if event == 5:
                return tokens
            if event:
                end = pos + int(event in (3, 4, 6))
                tokens.append((event, data[start:end]))
                start = pos = end
            else:
                pos += 1
                if not state:
                    start = pos
        self.fail("scanner stalled")

    def test_function(self):
        source = b"fn read(x:bytes<8>) -> i64\r\n\tlet n:i64 = -27\nreturn n\nend"
        expected = [(1,b"fn"), (1,b"read"), (3,b"("), (1,b"x"), (3,b":"),
                    (1,b"bytes"), (3,b"<"), (2,b"8"), (3,b">"), (3,b")"),
                    (4,b"->"), (1,b"i64"), (1,b"let"), (1,b"n"), (3,b":"),
                    (1,b"i64"), (3,b"="), (2,b"-27"), (1,b"return"), (1,b"n"), (1,b"end")]
        self.assertEqual(self.scan(source), expected)
        self.assertEqual(self.scan(b"a.b-c_1,0"), [(1,b"a.b-c_1"), (3,b","), (2,b"0")])
        self.assertEqual(self.scan(b""), [])

    def test_errors(self):
        for data, error, pos in [(b"x\n A",99,3), (b"1a",99,1), (b"x\x00",99,1),
                                 (b"ab -",103,4), (b"- ",103,1), (b"01",105,1),
                                 (b"-0",105,1), (b"a"*97,100,96), (b"ab \xff",99,3)]:
            self.assertEqual(self.scan(data), (error, pos))

    def test_protocol(self):
        for args in [(257,0,0), (256,0,99), (97,1<<48,1), (97,0,105)]:
            self.assertEqual(self.step(*args), 101)
        self.assertEqual(self.step(256, (1<<48)-1, 0), ((1<<48)-1)<<16 | 1280)

    def test_header(self):
        for ending in (b"", b"\r\n", b"\n"):
            self.assertEqual(self.scan(b"ailig 0.3"+ending, 120), [(7,b"ailig 0.3")])
        for data, pos in [(b"",0), (b"ailig 0.",8), (b"ailig 0.4",8),
                          (b"ailig 0.30",9), (b"ailig  0.3",6)]:
            self.assertEqual(self.scan(data, 120), (108,pos))

    def test_literal(self):
        import json
        for value in ["", "a, (b)", 'a"b', "á", "\n\t\r\b\f", "😀", "\\"]:
            literal = json.dumps(value).encode()
            self.assertEqual(self.scan(literal), [(6,literal)])
        for literal in [br'"\uAf00"', br'"\/"', '"ação"'.encode()]:
            self.assertEqual(self.scan(literal), [(6,literal)])
        for data, error, pos in [(b'"a',106,2), (b'"\n"',106,1),
                                 (br'"\x"',107,2), (br'"\u01Z0"',107,5),
                                 (br'"\u01"',107,5), (br'"\u01',106,5)]:
            self.assertEqual(self.scan(data), (error,pos))

    def test_source(self):
        data = b'ailig 0.3\nmodule test\nprofile pure\nlet a:char = char"x"\nlet b:bytes<1> = bytes"ff"'
        self.assertEqual(self.scan(data,120), [
            (7,b"ailig 0.3"), (1,b"module"), (1,b"test"), (1,b"profile"), (1,b"pure"),
            (1,b"let"), (1,b"a"), (3,b":"), (1,b"char"), (3,b"="), (1,b"char"), (6,b'"x"'),
            (1,b"let"), (1,b"b"), (3,b":"), (1,b"bytes"), (3,b"<"), (2,b"1"),
            (3,b">"), (3,b"="), (1,b"bytes"), (6,b'"ff"')])

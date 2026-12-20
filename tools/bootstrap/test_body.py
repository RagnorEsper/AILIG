"""Check entry parameters and direct returns against the structured compiler."""
from itertools import zip_longest
from pathlib import Path
import unittest

from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from tools.bootstrap import test_signature
from tools.novel.evaluate import ROOT, compile_both, execute_both

BAD = test_signature.BAD


def descriptor(pair):
    width, kind = pair
    return width * 16 + kind


class BodyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_signature.SignatureTests.setUpClass()
        cls.addClassCleanup(test_signature.SignatureTests.doClassCleanups)
        cls.reader = test_signature.SignatureTests()
        cls.path = cls.reader.path / "body"
        cls.path.mkdir()
        cls.artifact = compile_both(cls.path, (ROOT/"bootstrap/declaration.ailig").read_text(),
                                    entrypoint="body")

        cls.values = cls.reader.path / "values"
        cls.values.mkdir()
        cls.validator = compile_both(cls.values, (ROOT/"bootstrap/value.ailig").read_text())

    def valid_payload(self, tag, payload):
        capacity, kind = divmod(tag, 16)
        if kind >= 3:
            return payload is None
        if payload is None:
            return False
        state = 0
        for byte in (*payload, 256):
            result = execute_both(self.values, self.validator, [byte, capacity, kind, state])
            self.assertEqual(result["status"], "succeeded")
            state = result["receipt"]["result"]["value"]
            if state == BAD:
                return False
        return True

    def validate(self, header, source):
        signature = self.reader.parse(header)
        if signature == BAD:
            return False
        tokens = []
        for line in source.split(b"\n"):
            events = self.reader.scanner.scan(line)
            if not isinstance(events, list):
                return False
            tokens.extend(events)
            tokens.append((10, b""))
        params, output = signature
        expected = iter(descriptor(t) for _, t in params)
        current = next(expected, BAD)
        symbols = {}
        state = 0
        previous = b""
        local = payload = None

        def step(event, word, reference):
            args = [event, reference, descriptor(output), state, word]
            outcome = execute_both(self.path, self.artifact, args)
            self.assertEqual(outcome["status"], "succeeded")
            return outcome["receipt"]["result"]["value"]

        for event, raw in tokens:
            phase = state & 15
            if event == 10:
                if phase == 2:
                    state = step(10, 0, BAD)
                    if state == BAD or local is None or not self.valid_payload(state >> 4, payload):
                        return False
                    symbols[local] = state >> 4
                    local = payload = None
                continue
            if state == 18 and event == 1:
                local = raw
            if phase == 2 and event == 6:
                payload = raw[1:-1]
            if event == 1 and phase in (4, 5):
                if previous:
                    for a, b in zip_longest(previous, raw, fillvalue=0):
                        state = step(9, a*256+b, current)
                        if state == BAD:
                            return False
                previous = raw
            reference = symbols.get(raw, BAD) if phase == 13 or state == 18 else current
            words = raw if event == 2 else [int.from_bytes(raw, "little") if len(raw) <= 8 else 0]
            for index, word in enumerate(words):
                state = step(8 if index else event, word, reference)
                if state == BAD:
                    return False
                if state & 15 == 8:
                    symbols[previous] = state >> 8
                    current = next(expected, BAD)
        return step(5, 0, current) == 0

    def test_functions(self):
        cases = [
            ("a:u8", "x:u8", "u8", "x", True),
            ("a:bool,b:i64", "x:bool,y:i64", "i64", "y", True),
            ("a:string<12>", "x:string<12>", "string<12>", "x", True),
            ("a:u8", "x:i8", "i8", "x", False),
            ("a:u8", "x:u8,y:u8", "u8", "x", False),
            ("a:u8,b:u8", "x:u8", "u8", "x", False),
            ("a:u8,b:bool", "x:bool,y:u8", "u8", "y", False),
            ("a:bytes<2>", "x:bytes<3>", "bytes<3>", "x", False),
            ("a:u8", "x:u8", "i8", "x", False),
            ("a:u8", "x:u8", "u8", "a", False),
            ("a:u8", "x:u8", "u8", "missing", False),
        ]
        for params, entry, result, name, expected in cases:
            header = f"export fn f({params}) -> {result}"
            body = f"  block entry({entry})\n    return {name}\nend"
            with self.subTest(header=header, body=body):
                source = f"ailig 0.3\nmodule test\nprofile pure\n{header}\n{body}\n"
                try:
                    compile_g_structured_0_3(source)
                except (ValueError, BoundedSyntaxError):
                    accepted = False
                else:
                    accepted = True
                self.assertEqual(accepted, expected)
                self.assertEqual(self.validate(header.encode(), body.encode()), expected)

    def test_structure(self):
        for body in [b"block other(x:u8) return x end", b"block entry(x:u8) end",
                     b"block entry(x:u8) return x", b"block entry(x:u8) return x end end",
                     b"block entry(x:u8) return 1 end"]:
            self.assertFalse(self.validate(b"fn f(x:u8) -> u8", body), body)

    def test_locals(self):
        cases = [
            ("i8", ["let n:i8 = -128"], "n", True),
            ("bool", ["let n:u8 = 1", "let ok:bool = true"], "ok", True),
            ("u8", ["let n:u8 = 255", "let ok:bool = false"], "n", True),
            ("u8", ["let n:u8 = 1"], "x", True),
            ("string<3>", ['let s:string<3> = "abc"'], "s", True),
            ("bytes<1>", ['let b:bytes<1> = bytes"_w"'], "b", True),
            ("char", ['let c:char = char"é"'], "c", True),
            ("u8", ["let x:u8 = 1"], "x", False),
            ("u8", ["let n:u8 = 1", "let n:u8 = 2"], "n", False),
            ("u8", ["let n:u8 = 256"], "x", False),
            ("u8", ["let n:i8 = 1"], "n", False),
            ("bytes<2>", ['let b:bytes<1> = bytes"_w"'], "b", False),
            ("char", ['let c:char = char"ab"'], "c", False),
            ("u8", ['let b:bytes<1> = bytes"AB"'], "x", False),
            ("u8", ["let n:u8 ="], "n", False),
            ("u8", ["let n:u8 = 1"], "unknown", False),
        ]
        for result, declarations, name, expected in cases:
            header = f"export fn f(a:u8) -> {result}"
            body = "\n".join(["  block entry(x:u8)", *("    "+d for d in declarations),
                              "    return "+name, "end"])
            with self.subTest(body=body, result=result):
                source = f"ailig 0.3\nmodule test\nprofile pure\n{header}\n{body}\n"
                try:
                    compile_g_structured_0_3(source)
                except (ValueError, BoundedSyntaxError):
                    accepted = False
                else:
                    accepted = True
                self.assertEqual(accepted, expected)
                self.assertEqual(self.validate(header.encode(), body.encode()), expected)

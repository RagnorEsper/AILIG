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

    def validate(self, header, source, functions=None):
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
        return self.validate_tokens(signature, tokens, functions)

    def validate_tokens(self, signature, tokens, functions=None, edge=None, calls=None):
        params, output = signature
        expected = iter(descriptor(t) for _, t in params)
        current = next(expected, BAD)
        symbols = {}
        state = 0
        previous = b""
        local = payload = None
        arguments = iter(())
        functions = functions or {}

        def step(event, word, reference):
            args = [event, reference, descriptor(output), state, word]
            outcome = execute_both(self.path, self.artifact, args)
            self.assertEqual(outcome["status"], "succeeded")
            return outcome["receipt"]["result"]["value"]

        for event, raw in tokens:
            phase = state & 15
            invocation = state >> 48 if phase == 2 else 0
            if event == 10:
                if phase == 2:
                    state = step(10, 0, next(arguments, BAD) if invocation == 2 else BAD)
                    if state == BAD or local is None:
                        return False
                    if not invocation and not self.valid_payload(state >> 4, payload):
                        return False
                    symbols[local] = state >> 4
                    local = payload = None
                continue
            if invocation:
                if invocation == 1:
                    params, result = functions.get(raw, ([], None))
                    if calls is not None and result is not None:
                        calls.append(raw)
                    arguments = iter(descriptor(t) for _, t in params)
                    state = step(event, 0, descriptor(result) if result is not None else BAD)
                else:
                    state = step(event, symbols.get(raw, BAD), next(arguments, BAD))
                if state == BAD:
                    return False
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
            inner = state >> 4
            if phase == 2 and inner < 65536 and inner & 15 == 11 and event == 1 and b"." in raw:
                parts = raw.split(b".")
                if len(parts) not in (2, 3) or not all(parts) or any(len(x) > 8 for x in parts[:2]):
                    return False
                for stage, part in enumerate(parts, 11):
                    if len(part) > 10:
                        return False
                    state = step(stage, int.from_bytes(part[:8], "little"),
                                 int.from_bytes(part[8:], "little"))
                    if state == BAD:
                        return False
                continue
            operation = phase == 2 and inner >= 1 << 40
            reference = symbols.get(raw, BAD) if phase == 13 or state == 18 or operation else current
            words = raw if event == 2 else [int.from_bytes(raw, "little") if len(raw) <= 8 else 0]
            for index, word in enumerate(words):
                state = step(8 if index else event, word, reference)
                if state == BAD:
                    return False
                if state & 15 == 8:
                    symbols[previous] = state >> 8
                    current = next(expected, BAD)
        if edge is not None:
            return state & 15 == 9 and current == BAD and edge(symbols)
        return step(5, 0, current) == 0

    def check_function(self, header, body, expected):
        source = f"ailig 0.3\nmodule test\nprofile pure\n{header}\n{body}\n"
        try:
            compile_g_structured_0_3(source)
        except (ValueError, BoundedSyntaxError):
            accepted = False
        else:
            accepted = True
        self.assertEqual(accepted, expected)
        self.assertEqual(self.validate(header.encode(), body.encode()), expected)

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
                self.check_function(header, body, expected)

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
                self.check_function(header, body, expected)

    def test_arithmetic(self):
        cases = [
            ("u8", ["let n:u8 = 2", "let t:u8 = u8.add.checked x n",
                    "let z:u8 = u8.mul.wrapping t x"], True),
            ("i128", ["let n:i128 = -1", "let z:i128 = i128.sub.saturating x n"], True),
            ("i16", ["let z:i16 = i16.div.checked x x"], True),
            ("u64", ["let z:u64 = u64.rem x x"], True),
            ("u8", ["let z:u8 = i8.add.checked x x"], False),
            ("u8", ["let z:u8 = u8.add.checked x y"], False),
            ("u8", ["let z:u8 = u8.add.checked z x"], False),
            ("u8", ["let n:i8 = 1", "let z:u8 = u8.mul.checked n x"], False),
            ("u8", ["let z:u8 = u8.sub.checked x"], False),
            ("u8", ["let z:u8 = u8.div.wrapping x x"], False),
            ("u8", ["let z:u8 = u8.add.checked x x x"], False),
            ("u8", ["let z:u8 = u8.add.checked x 1"], False),
            ("u8", ["let z:u8 = u8.add.saturati x x"], False),
            ("u8", ["let z:u8 = u8.unknown.checked x x"], False),
        ]
        for kind, declarations, expected in cases:
            header = f"export fn f(x:{kind}) -> {kind}"
            body = "\n".join([f"  block entry(x:{kind})", *("    "+d for d in declarations),
                              "    return z", "end"])
            with self.subTest(body=body):
                self.check_function(header, body, expected)

    def test_logic(self):
        cases = [
            ("a:i128,b:i128", ["let z:bool = i128.lt a b"], True),
            ("a:u8,b:u8", ["let t:u8 = u8.add.checked a b", "let z:bool = u8.ge t b"], True),
            ("a:i32,b:i32", ["let x:bool = i32.eq a b", "let z:bool = bool.not x"], True),
            ("a:u16,b:u16", ["let x:bool = u16.le a b", "let y:bool = u16.gt a b",
                             "let z:bool = bool.or x y"], True),
            ("a:bool", ["let b:bool = true", "let z:bool = bool.and a b"], True),
            ("a:i8,b:u8", ["let z:bool = i8.eq a b"], False),
            ("a:u16,b:u32", ["let z:bool = u32.lt a b"], False),
            ("a:bool", ["let z:bool = bool.not a a"], False),
            ("a:bool", ["let z:bool = bool.or a"], False),
            ("a:bool", ["let z:bool = bool.and a missing"], False),
            ("a:u64", ["let z:bool = bool.not a"], False),
            ("a:u8", ["let z:bool = u8.add.checked a a"], False),
            ("a:u8", ["let z:u8 = u8.eq a a", "let ok:bool = true"], False),
            ("a:bool", ["let z:bool = bool.eq a a"], False),
            ("a:u8", ["let z:bool = u8.lt.checked a a"], False),
        ]
        for params, lines, expected in cases:
            header = f"export fn f({params}) -> bool"
            name = "ok" if lines[-1].startswith("let ok:") else "z"
            body = "\n".join([f"  block entry({params})", *("    "+d for d in lines),
                              "    return "+name, "end"])
            with self.subTest(body=body):
                self.check_function(header, body, expected)

    def test_bitwise(self):
        cases = [
            ("a:u8,b:u8", "u8", ["let t:u8 = u8.and a b", "let z:u8 = u8.not t"], True),
            ("a:i128,b:i128", "i128", ["let t:i128 = i128.or a b",
                                        "let z:i128 = i128.xor t a"], True),
            ("a:i16,b:u32", "i16", ["let z:i16 = i16.shr a b"], True),
            ("a:u64", "u64", ["let n:u32 = 3", "let z:u64 = u64.shl a n"], True),
            ("a:u32", "u32", ["let z:u32 = u32.shr a a"], True),
            ("a:u8,b:i8", "u8", ["let z:u8 = u8.and a b"], False),
            ("a:u8", "u8", ["let z:u8 = u8.not a a"], False),
            ("a:u8", "u8", ["let z:u8 = u8.or a"], False),
            ("a:u8", "u8", ["let z:u8 = u8.xor a missing"], False),
            ("a:i16,b:i32", "i16", ["let z:i16 = i16.shr a b"], False),
            ("a:u64", "u64", ["let z:u64 = u64.shl a a"], False),
            ("a:i64,b:u32", "i64", ["let z:i64 = i64.shl b a"], False),
            ("a:u8,b:u32", "u8", ["let z:u8 = u8.shr.checked a b"], False),
            ("a:u8,b:u32", "u8", ["let z:u8 = u8.shr a b b"], False),
            ("a:u8", "bool", ["let z:bool = u8.not a"], False),
        ]
        for params, result, lines, expected in cases:
            header = f"export fn f({params}) -> {result}"
            body = "\n".join([f"  block entry({params})", *("    "+d for d in lines),
                              "    return z", "end"])
            with self.subTest(body=body):
                self.check_function(header, body, expected)

    def test_casts(self):
        cases = [
            ("u8", "i128", ["let z:i128 = u8.to-i128.checked x"], True),
            ("i128", "u8", ["let z:u8 = i128.to-u8.saturating x"], True),
            ("i64", "u32", ["let z:u32 = i64.to-u32.wrapping x"], True),
            ("u16", "u16", ["let z:u16 = u16.to-u16.checked x"], True),
            ("u64", "u64", ["let t:u32 = u64.to-u32.checked x",
                              "let z:u64 = u64.shr x t"], True),
            ("i8", "u64", ["let t:i16 = i8.to-i16.checked x",
                             "let z:u64 = i16.to-u64.wrapping t"], True),
            ("u8", "i32", ["let z:i32 = i8.to-i32.checked x"], False),
            ("u8", "i32", ["let z:i32 = u8.to-u32.checked x"], False),
            ("u8", "i32", ["let z:i32 = u8.to-i32 x"], False),
            ("u8", "i32", ["let z:i32 = u8.to-i32.truncate x"], False),
            ("u8", "i32", ["let z:i32 = u8.to-i32.checked x x"], False),
            ("u8", "i32", ["let z:i32 = u8.to-i32.checked missing"], False),
            ("bool", "u8", ["let z:u8 = bool.to-u8.checked x"], False),
            ("u8", "bool", ["let z:bool = u8.to-bool.checked x"], False),
            ("u8", "i32", ["let z:i32 = u8.add.checked x x"], False),
        ]
        for source, result, lines, expected in cases:
            header = f"export fn f(x:{source}) -> {result}"
            body = "\n".join([f"  block entry(x:{source})", *("    "+d for d in lines),
                              "    return z", "end"])
            with self.subTest(body=body):
                self.check_function(header, body, expected)

    def test_calls(self):
        helpers = {
            "choose": ("a:u8,b:bool", "u8", "    return a"),
            "empty": ("", "u8", "    let n:u8 = 0\n    return n"),
            "identity.long": ("v:u8", "u8", "    return v"),
            "text": ("s:string<3>", "string<3>", "    return s"),
        }
        functions = {}
        sources = []
        for name, (params, result, body) in helpers.items():
            header = f"fn {name}({params}) -> {result}"
            signature = self.reader.parse(header.encode())
            self.assertNotEqual(signature, BAD)
            functions[name.encode()] = signature
            sources.append(f"{header}\n  block entry({params})\n{body}\nend")
        cases = [
            ("u8", ["let z:u8 = call empty"], True),
            ("u8", ["let z:u8 = call choose x y"], True),
            ("u8", ["let t:u8 = call empty", "let z:u8 = call identity.long t"], True),
            ("u8", ["let call:u8 = 3", "let z:u8 = call choose call y"], True),
            ("string<3>", ['let s:string<3> = "abc"', "let z:string<3> = call text s"], True),
            ("u8", ["let z:u8 = call choose y x"], False),
            ("u8", ["let z:u8 = call choose x"], False),
            ("u8", ["let z:u8 = call empty x"], False),
            ("u8", ["let z:u8 = call empty unknown"], False),
            ("u8", ["let z:u8 = call choose x unknown"], False),
            ("u8", ["let z:u8 = call missing"], False),
            ("u8", ["let z:u8 = call"], False),
            ("u8", ["let z:u8 = call identity.long 1"], False),
            ("i8", ["let z:i8 = call empty"], False),
            ("string<2>", ['let s:string<3> = "abc"', "let z:string<2> = call text s"], False),
            ("u8", ["let z:u8 = call identity.long z"], False),
        ]
        for result, lines, expected in cases:
            header = f"export fn use(x:u8,y:bool) -> {result}"
            body = "\n".join(["  block entry(x:u8,y:bool)", *("    "+d for d in lines),
                              "    return z", "end"])
            with self.subTest(body=body):
                source = "\n".join(["ailig 0.3", "module test", "profile pure",
                                    *sources, header, body, ""])
                try:
                    compile_g_structured_0_3(source)
                except (ValueError, BoundedSyntaxError):
                    accepted = False
                else:
                    accepted = True
                self.assertEqual(accepted, expected)
                self.assertEqual(self.validate(header.encode(), body.encode(), functions), expected)

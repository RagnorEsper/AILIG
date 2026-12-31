"""Check entry parameters and direct returns against the structured compiler."""
from pathlib import Path
import unittest

from tools.bootstrap import driver

from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from tools.bootstrap import test_signature
from tools.novel.evaluate import ROOT, compile_both, execute_both

BAD = test_signature.BAD


class BodyTests(unittest.TestCase, driver.Body):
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

    def step(self, *args):
        outcome = execute_both(self.path, self.artifact, args)
        self.assertEqual(outcome["status"], "succeeded")
        return outcome["receipt"]["result"]["value"]

    def value_step(self, *args):
        outcome = execute_both(self.values, self.validator, args)
        self.assertEqual(outcome["status"], "succeeded")
        return outcome["receipt"]["result"]["value"]

    validate_module = None

    def check_source(self, source, expected):
        try:
            compile_g_structured_0_3(source)
        except (ValueError, BoundedSyntaxError):
            accepted = False
        else:
            accepted = True
        self.assertEqual(accepted, expected)
        if self.validate_module is not None:
            self.assertEqual(self.validate_module(source.encode()), "ok" if expected else "invalid")

    def check_function(self, header, body, expected):
        source = f"ailig 0.3\nmodule test\nprofile pure\n{header}\n{body}\n"
        self.check_source(source, expected)
        self.assertEqual(self.validate(header.encode(), body.encode()), expected)

    def test_record_offsets(self):
        for width, expected, position, offset in (
            (1, 1, 3, 3), (2, 2, 3, 4), (4, 4, 5, 8), (8, 8, 8, 8),
            (8, 8, 63, 64), (0, 0, 0, BAD), (3, 3, 6, BAD), (1, 2, 1, BAD),
            (8, 8, 65, BAD), (16, 16, 0, BAD),
        ):
            with self.subTest(width=width, position=position):
                self.assertEqual(self.step(36, width, expected, position, 0), offset)

    def test_memory_lifetime(self):
        for op, first, second, live, result in (
            (1, 1, 0, 0, 2), (2, 2, 1, 1, 3), (3, 2, 0, 1, 1),
            (4, 2, 0, 1, 3), (5, 1, 0, 0, 1), (5, 1, 0, 1, BAD),
            (2, 2, 2, 1, BAD), (3, 4, 0, 1, BAD), (4, 4, 0, 1, BAD),
            (3, 2, 0, 0, BAD), (1, 2, 0, 1, BAD), (5, 2, 0, 1, BAD),
        ):
            with self.subTest(op=op, first=first, second=second, live=live):
                self.assertEqual(self.step(35, op, first, second, live), result)

    def test_operation_components(self):
        for byte, offset, stage, expected in (
            (97, 0, 11, 1), (46, 0, 11, BAD), (46, 3, 11, 11),
            (256, 3, 12, 12), (97, 7, 12, 1), (97, 8, 12, BAD),
            (97, 8, 13, 2), (97, 9, 13, 2), (97, 10, 13, BAD),
            (46, 8, 13, BAD), (256, 10, 13, 13), (256, 0, 13, BAD),
            (256, 11, 13, BAD), (256, 8, 14, BAD), (257, 3, 11, BAD),
        ):
            with self.subTest(byte=byte, offset=offset, stage=stage):
                self.assertEqual(self.step(34, byte, offset, stage, 0), expected)

    def test_token_dispatch(self):
        operand = (1 << 44) | 2
        callee = (1 << 48) | 2
        arguments = (2 << 48) | 2
        invalid = (3 << 48) | 2
        for event, dotted, state, expected in (
            (1, 0, 0, 0), (1, 0, 13, 1), (1, 0, 18, 2),
            (6, 0, 2, 3), (6, 0, operand, 4),
            (1, 0, 4, 5), (1, 0, 5, 5), (2, 0, 5, 0),
            (1, 1, 178, 6), (1, 0, 178, 0), (1, 1, (1 << 20) | 178, 0),
            (1, 0, operand, 1), (1, 1, callee, 7), (1, 0, arguments, 8),
            (10, 0, 9, 9), (10, 0, 2, 10), (10, 0, callee, 11),
            (10, 0, arguments, 12), (1, 0, invalid, BAD), (10, 0, invalid, BAD),
        ):
            with self.subTest(event=event, dotted=dotted, state=state):
                self.assertEqual(self.step(33, event, dotted, state, 0), expected)

    def test_instruction_cursor(self):
        for index, total, width, keyword, expected in (
            (0, 2, 4, b"block", 1), (0, 2, 3, b"block", BAD),
            (0, 1, 4, b"block", BAD), (0, 2, 4, b"let", BAD),
            (1, 3, 6, b"let", 2), (1, 3, 2, b"return", BAD),
            (1, 3, 4, b"jump", BAD), (1, 2, 6, b"let", BAD),
            (1, 2, 2, b"return", 0), (1, 2, 3, b"return", BAD),
            (2, 3, 4, b"jump", BAD - 1), (2, 3, 10, b"branch", BAD - 1),
            (2, 2, 2, b"return", BAD), (0, 1048577, 4, b"block", BAD),
        ):
            with self.subTest(index=index, total=total, width=width, keyword=keyword):
                word = int.from_bytes(keyword, "little")
                self.assertEqual(self.step(32, index, total, width, word), expected)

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
                self.check_source(source, expected)
                self.assertEqual(self.validate(header.encode(), body.encode(), functions), expected)

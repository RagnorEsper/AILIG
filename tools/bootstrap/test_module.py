"""Validate pure modules with direct calls, including disconnected components."""
import unittest

from tools.bootstrap import driver

from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from tools.bootstrap import test_graph
from tools.novel.evaluate import ROOT, compile_both, execute_both


class ModuleTests(unittest.TestCase, driver.Module):
    @classmethod
    def setUpClass(cls):
        test_graph.GraphTests.setUpClass()
        cls.addClassCleanup(test_graph.GraphTests.doClassCleanups)
        cls.graph = test_graph.GraphTests()
        cls.path = cls.graph.reader.path / "module"
        cls.path.mkdir()
        cls.artifact = compile_both(cls.path, (ROOT / "bootstrap/module.ailig").read_text())

    def setUp(self):
        self.reset_cache()

    def step(self, action, first, second):
        result = execute_both(self.path, self.artifact, [action, first, second])
        self.assertEqual(result["status"], "succeeded")
        return result["receipt"]["result"]["value"]

    def test_json_structure(self):
        for state, byte, expected in (
            (1, "}", 1), (1, '"', 2), (1, "]", 0), (1, "1", 0),
            (2, "]", 1), (2, "{", 3), (3, '"', 2), (3, "}", 0),
            (4, "[", 3), (5, "}", 1), (5, ",", 4), (5, "]", 0),
            (6, "]", 1), (6, ",", 4), (6, "}", 0), (7, ":", 5),
            (7, ",", 0), (8, ":", 0),
        ):
            self.assertEqual(self.step(135, ord(byte), state), expected)
        self.assertEqual(self.step(135, 256, 4), 0)
        for char, index, expected in (
            ("a", 0, 1), ("z", 95, 1), ("a", 96, 0), ("A", 0, 0),
            ("0", 0, 0), ("9", 1, 1), ("_", 0, 0), ("_", 1, 1),
            (".", 1, 1), ("-", 1, 1), ("/", 1, 0), ("{", 1, 0),
        ):
            self.assertEqual(self.step(143, ord(char), index), expected)

    def test_json_scalars(self):
        for prefix, kind in (
            (b"{", 1), (b"[", 2), (b'"', 3), (b"null,", 4),
            (b"true]", 5), (b"false", 6), (b"0", 7), (b"9", 8),
            (b"fals", 0), (b"Null", 0), (b"tru", 0), (b"-1", 0),
        ):
            self.assertEqual(self.step(111, int.from_bytes(prefix, "little"), 32), kind)
        self.assertEqual(self.step(111, 123, 33), 0)
        for byte, length, expected in (
            (31, 0, driver.BAD), (32, 0, 1), (92, 0, driver.BAD),
            (126, 127, 1), (127, 0, driver.BAD), (34, 128, 0), (65, 128, driver.BAD),
        ):
            self.assertEqual(self.step(119, byte, length), expected)
        self.assertEqual(self.step(127, 48, 19), 1)
        self.assertEqual(self.step(127, 57, 20), driver.BAD)
        self.assertEqual(self.step(127, 44, 20), 0)

    def test_input_dispatch(self):
        for mode, size, expected in (
            (0, 1048576, 0), (0, 1048577, 7), (1, 8, 1), (1, 9, 6),
            (2, 1048576, 6), (4, 1048577, 7), (3, 67108864, 3),
            (5, 67108864, 5), (3, 67108865, driver.BAD), (6, 0, driver.BAD),
        ):
            self.assertEqual(self.step(95, mode, size), expected)
        for prefix, expected in (
            (b"ailig memory 0.4", 1), (b"ailig memory 0.", 0),
            (b"ailig 0.4", 1), (b"ailig 0.4 extra", 1), (b"ailig 0.3", 0),
        ):
            self.assertEqual(self.step(103, int.from_bytes(prefix[:8], "little"),
                                       int.from_bytes(prefix[8:], "little")), expected)

    def test_channel_and_frame(self):
        for kind, mode, response in (
            (0, 1, 0), (1, 1, 1), (1, 2, 5), (1, 3, 1), (2, 0, 6),
            (3, 4, 5), (4, 1, 1), (5, 5, 5), (6, 4, 5), (7, 1, 5),
            (8, 0, driver.BAD), (0, 6, driver.BAD),
        ):
            self.assertEqual(self.step(79, kind, mode), response)
        for kind, n, response in (
            (0, 0, 8), (0, 8, 8), (0, 16, 24), (0, 7, driver.BAD),
            (1, 6, 0), (1, 7, 16), (1, 8, 16), (1, 9, 32),
            (2, 5, 5), (2, 6, 8), (2, 9, 32), (2, 1048577, driver.BAD),
        ):
            self.assertEqual(self.step(87, kind, n), response)

    def test_diagnostic_chunks(self):
        packed = 7 | 1234567 << 8 | 42 << 29 | 99 << 50
        for index, text in enumerate((b"line ", b"1234567", b" byte ", b"42",
                                      b" scanner", b" ", b"99", b"\n", b"")):
            self.assertEqual(self.step(71, packed, index), int.from_bytes(text, "little"))
        self.assertEqual(self.step(71, 0, 0), int.from_bytes(b"ok\n", "little"))
        self.assertEqual(self.step(71, 8, 0), driver.BAD)
        self.assertEqual(self.step(71, 0, 9), driver.BAD)
        self.assertEqual(self.step(71, (1 << 58) | 7, 1), driver.BAD)

    def test_cursor_bounds(self):
        for packed, limit, result in (
            (0, 1, 9), (1, 1, 8), (5 << 8, 0, 3), (99, 0, 4),
            ((3 << 16) | (1 << 8), 3, 26), ((3 << 16) | (3 << 8), 4, 34),
            (4 << 16, 3, driver.BAD), (0, 1 << 21, driver.BAD),
            (3 << 8, 0, driver.BAD), (driver.BAD, 1 << 20, driver.BAD),
        ):
            with self.subTest(packed=packed, limit=limit):
                self.assertEqual(self.step(63, packed, limit), result)

    def test_line_states(self):
        for byte, prior, expected in (
            (9, 0, 0), (32, 0, 0), (35, 0, 2), (97, 0, 1), (35, 1, 3),
            (13, 3, 4), (11, 4, 4), (97, 4, 3), (0, 2, 2), (10, 2, 5),
            (10, 0, 5), (10, 1, 6), (256, 4, 6), (256, 2, 5),
            (257, 0, driver.BAD), (32, 5, driver.BAD),
        ):
            with self.subTest(byte=byte, prior=prior):
                self.assertEqual(self.step(55, byte, prior), expected)

    def test_buffers(self):
        bad = driver.BAD
        for action, limit in ((15, 1 << 20), (23, 1 << 26), (31, 1 << 20)):
            for used, more, expected in (
                (0, 1, 256), (128, 129, 257), (256, 1, 512),
                (limit - 1, 1, limit), (limit, 0, limit), (limit, 1, bad),
                (0, limit, limit), (limit + 1, 0, bad), (1, bad, bad), (bad, 1, bad),
            ):
                with self.subTest(action=action, used=used, more=more):
                    self.assertEqual(self.step(action, used, more), expected)
        for start, length, size, expected in (
            (0, 1, 1, 1), (3, 2, 5, 5), (3, 3, 5, bad),
            (0, 0, 1, bad), (0, 1, 1048577, bad), (1048575, 1, 1048576, 1048576),
            (0xffffffff, 2, 1, bad), (2, 0xffffffff, 1, bad),
        ):
            with self.subTest(start=start, length=length, size=size):
                self.assertEqual(self.step(39, length << 32 | start, size), expected)
        self.assertEqual(self.step(47, 0, 0), bad)

    def test_command(self):
        for arg, mode in ((b"--validate", 1), (b"--cir", 2), (b"--check-cir", 3),
                          (b"--asm", 4), (b"--asm-cir", 5), (b"--asm-cirx", 0),
                          (b"--check-", 0), (b"-", 0), (b"input.ailig", 0)):
            with self.subTest(arg=arg):
                low = int.from_bytes(arg[:8], "little")
                high = int.from_bytes(arg[8:], "little")
                self.assertEqual(self.step(7, low, high), mode)

    def test_module_cursor(self):
        # Two four-row functions. The export may be in either position.
        for first, second in ((0, 1), (1, 0), (1, 1), (0, 0)):
            with self.subTest(first=first, second=second):
                state = self.step(2, 3 * 2 + first, 8)
                self.assertEqual(state, 4 * 8 + 2 + first)
                state = self.step(state, 7 * 2 + second, 8)
                if not (first or second):
                    self.assertEqual(state, driver.BAD)
                    continue
                self.assertEqual(state, 4)
                state = self.step(state, 3 * 2 + first, 8)
                self.assertEqual(state, 4 * 8 + 4)
                self.assertEqual(self.step(state, 7 * 2 + second, 8), 5)

        for state, end, size in ((2, 0, 4), (2, 4, 4), (34, 3, 8), (36, 4, 8),
                                 (5, 3, 4), (6, 3, 4), (2, 3, 1048577)):
            with self.subTest(state=state, end=end, size=size):
                self.assertEqual(self.step(state, end * 2 + 1, size), driver.BAD)
        self.assertEqual(self.step(2, 2 * 1048575 + 1, 1048576), 4)

    def test_modules(self):
        header = "ailig 0.3\nmodule test\nprofile pure\n"

        def fn(name, target=None, public=False):
            decl = "export fn" if public else "fn"
            body = f"let n:u8 = call {target} x\n    return n" if target else "return x"
            return f"{decl} {name}(x:u8) -> u8\n  block entry(x:u8)\n    {body}\nend\n"

        start = fn("a", "ab", True)
        helper = fn("ab")
        root = fn("a", public=True)
        cases = [
            (start + helper, "ok"),
            (root + fn("ab", "a", True) + fn("b", "a"), "ok"),
            (root + helper, "ok"),
            (root + fn("ab", "b") + fn("b", "ab"), "cycle"),
            (fn("a", "a", True), "cycle"),
            (start + fn("ab", "a"), "cycle"),
            (start, "invalid"),
            (start + helper.replace("u8", "i8"), "invalid"),
            (root + root, "invalid"),
            (helper + root, "invalid"),
            (helper, "invalid"),
            (root.rstrip()[:-3], "invalid"),
        ]
        for body, expected in cases:
            with self.subTest(body=body):
                source = header + body
                try:
                    compile_g_structured_0_3(source)
                except (ValueError, BoundedSyntaxError):
                    accepted = False
                else:
                    accepted = True
                self.assertEqual(accepted, expected == "ok")
                self.assertEqual(self.validate(source.encode()), expected)

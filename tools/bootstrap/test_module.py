"""Validate pure modules with direct calls, including disconnected components."""
from functools import lru_cache
from itertools import zip_longest
import unittest

from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from tools.bootstrap import test_graph
from tools.novel.evaluate import ROOT, compile_both, execute_both


class ModuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_graph.GraphTests.setUpClass()
        cls.addClassCleanup(test_graph.GraphTests.doClassCleanups)
        cls.graph = test_graph.GraphTests()
        cls.path = cls.graph.reader.path / "module"
        cls.path.mkdir()
        cls.artifact = compile_both(cls.path, (ROOT / "bootstrap/module.ailig").read_text())

    def setUp(self):
        reader = self.graph.reader
        self.scan = lru_cache(maxsize=128)(reader.scanner.scan)
        self.signature = lru_cache(maxsize=64)(reader.parse_tokens)

    def step(self, action, first, second):
        result = execute_both(self.path, self.artifact, [action, first, second])
        self.assertEqual(result["status"], "succeeded")
        return result["receipt"]["result"]["value"]

    def ordered(self, previous, name):
        for a, b in zip_longest(previous, name, fillvalue=0):
            result = self.step(0, a, b)
            if result:
                return result == 1
        return False

    def validate(self, source):
        lines = [line.strip() for line in source.split(b"\n") if line.strip()]
        if len(lines) < 7 or lines[0] != b"ailig 0.3" or lines[2] != b"profile pure":
            return "invalid"
        module = self.scan(lines[1])
        if (not isinstance(module, list) or len(module) != 2
                or module[0] != (1, b"module") or module[1][0] != 1):
            return "invalid"
        functions = {}
        bodies = {}
        previous = b""
        exports = 0
        current = None
        for line in lines[3:]:
            tokens = self.scan(line)
            if not isinstance(tokens, list) or not tokens:
                return "invalid"
            if current is None:
                signature = self.signature(tuple(tokens))
                if signature == test_graph.BAD:
                    return "invalid"
                public = tokens[0] == (1, b"export")
                name = tokens[2 if public else 1][1]
                if not self.ordered(previous, name):
                    return "invalid"
                previous = name
                exports += int(public)
                functions[name] = signature
                current = bodies[name] = []
            current.append(tokens)
            if tokens == [(1, b"end")]:
                current = None
        if current is not None or self.step(1, exports, len(functions)) != 1:
            return "invalid"

        calls = {name: [] for name in functions}
        for name, body in bodies.items():
            result = self.graph.validate_lines(body, functions, calls[name], functions[name])
            if result != "ok":
                return result
        # Private functions need not be reachable from an export.
        return self.graph.traverse(calls, tuple(functions))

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

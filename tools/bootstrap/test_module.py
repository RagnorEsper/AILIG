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

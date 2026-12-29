"""Compose the experimental recognizers on complete multi-block functions."""
import unittest

from tools.bootstrap import driver

from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from tools.bootstrap import test_body, test_flow
from tools.novel.evaluate import ROOT, compile_both, execute_both

BAD = test_body.BAD


class GraphTests(unittest.TestCase, driver.Graph):
    @classmethod
    def setUpClass(cls):
        test_body.BodyTests.setUpClass()
        cls.addClassCleanup(test_body.BodyTests.doClassCleanups)
        cls.body = test_body.BodyTests()
        cls.reader = cls.body.reader
        cls.flow = test_flow.FlowTests()
        for target, name in [(cls.flow, "flow"), (cls, "graph")]:
            target.path = cls.reader.path / name
            target.path.mkdir()
            target.artifact = compile_both(target.path, (ROOT / f"bootstrap/{name}.ailig").read_text(),
                                           entrypoint="core" if name=="graph" else "main")

    def step(self, *args):
        out = execute_both(self.path, self.artifact, list(args))
        self.assertEqual(out["status"], "succeeded")
        return out["receipt"]["result"]["value"]

    def test_functions(self):
        start = "export fn f(a:u8,b:bool) -> u8\n  block entry(a:u8,b:bool)\n    "
        join = "\n  block join(n:u8)\n    return n"
        diamond = ("branch b then left(a) else right(a)\n  block left(x:u8)\n    jump join(x)"
                   + join + "\n  block right(y:u8)\n    jump join(y)")
        cases = [
            (diamond, "ok"),
            ("let k:u8 = 7\n    jump join(k)" + join, "ok"),
            ("jump join(b)" + join, "invalid"),
            ("jump join()" + join, "invalid"),
            ("jump missing(a)" + join, "invalid"),
            ("jump join(a)" + join.replace("return n", "return a"), "invalid"),
            ("jump join(a)" + join + join, "invalid"),
            ("return a" + join, "unreachable"),
            ("jump entry(a,b)", "cycle"),
            ("jump join(a)\n  block join(n:u8)\n    jump join(n)", "cycle"),
        ]
        for body, expected in cases:
            with self.subTest(body=body):
                source = start + body + "\nend\n"
                try:
                    compile_g_structured_0_3("ailig 0.3\nmodule test\nprofile pure\n" + source)
                except (ValueError, BoundedSyntaxError):
                    accepted = False
                else:
                    accepted = True
                self.assertEqual(accepted, expected == "ok")
                self.assertEqual(self.validate(source.encode()), expected)

    def test_walk_cursor(self):
        for depth, index, limit, expected in (
            (0, 0, 0, 8), (0, 0, 1, 5), (0, 1, 1, 8),
            (1, 0, 0, 7), (2, 5, 6, 6), (2, 6, 6, 7),
            (1048576, 1048575, 1048576, 6),
            (0, 2, 1, BAD), (1, 1, 0, BAD),
            (1048577, 0, 0, BAD), (0, 0, 1048577, BAD),
        ):
            with self.subTest(depth=depth, index=index, limit=limit):
                self.assertEqual(self.step(3, depth, index, limit), expected)

    def test_topology(self):
        nodes = [b"entry"] + [str(i).encode() for i in range(70)]
        graph = {name: nodes[i+1:i+2] for i, name in enumerate(nodes)}
        self.assertEqual(self.traverse(graph), "ok")
        graph[nodes[-1]] = [nodes[1]]
        self.assertEqual(self.traverse(graph), "cycle")
        self.assertEqual(self.traverse({b"entry": [], b"x": [b"x"]}), "unreachable")
        for event in [(1, 0, 1, 0), (0, 0, 1, 1), (2, 0, 0, 0), (2, 0, 1, 2)]:
            self.assertEqual(self.step(*event), BAD)

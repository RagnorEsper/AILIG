"""Check native scopes and iterative DFS against the hosted oracle."""
from pathlib import Path
import random
import os
import subprocess
import tempfile
import unittest

from tools.bootstrap import native


class ScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        lib, _ = native.build(cls.root)
        cls.graph = native.recognizer(lib).graph
        cls.oracle = native.recognizer(lib, {}).graph

    def test_scope(self):
        make = self.graph.body.make_symbols
        scope = make()
        for i in range(4096):
            scope[b"x"*92 + str(i).zfill(4).encode()] = i
        for i in reversed(range(4096)):
            self.assertEqual(scope.get(b"x"*92 + str(i).zfill(4).encode()), i)
        scope[b"a"] = 0
        scope[b"i"] = 7
        with self.assertRaises(ValueError):
            scope[b"a"] = 1
        self.assertEqual(scope.get(b"a"), 0)
        self.assertEqual(scope.get(b"i"), 7)
        self.assertIsNone(make().get(b"a"))
        self.assertEqual(scope.get(b"missing", 8), 8)

    def test_shapes(self):
        rng = random.Random(64065)
        for size in range(1, 65):
            nodes = [str(i).encode() for i in range(size)]
            graph = {n: rng.choices(nodes, k=rng.randrange(4)) for n in nodes}
            for roots in (nodes[:1], nodes):
                self.assertEqual(self.graph.traverse(graph, roots), self.oracle.traverse(graph, roots))
        self.assertEqual(self.graph.traverse({b"entry": [b"missing"]}), "invalid")

    def test_depth(self):
        nodes = [b"entry"] + [str(i).encode() for i in range(20000)]
        graph = {n: nodes[i+1:i+2] for i, n in enumerate(nodes)}
        self.assertEqual(self.graph.traverse(graph), "ok")
        graph[nodes[-1]] = [nodes[1]]
        self.assertEqual(self.graph.traverse(graph), "cycle")

    def test_static(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "check"
            subprocess.run(["cc", "-std=c11", "-O2", "-static", "-Wall", "-Wextra", "-Werror",
                            "-Wl,-z,noexecstack", Path(__file__).with_name("check_scopes.c"),
                            self.root / "bootstrap.o", "-o", exe], check=True)
            command = [exe]
            if os.getenv("AILIG_ISOLATED") == "1":
                command = ["unshare", "-Ur", "--", "chroot", tmp, "/check"]
            subprocess.run(command, check=True, timeout=10)

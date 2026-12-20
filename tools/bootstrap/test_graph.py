"""Compose the experimental recognizers on complete multi-block functions."""
import unittest

from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from tools.bootstrap import test_body, test_flow
from tools.novel.evaluate import ROOT, compile_both, execute_both

BAD = test_body.BAD


class GraphTests(unittest.TestCase):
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
            target.artifact = compile_both(target.path, (ROOT / f"bootstrap/{name}.ailig").read_text())

    def step(self, *args):
        out = execute_both(self.path, self.artifact, list(args))
        self.assertEqual(out["status"], "succeeded")
        return out["receipt"]["result"]["value"]

    def traverse(self, graph, roots=(b"entry",)):
        colors = {}
        stack = [(0, root) for root in reversed(roots)]
        while stack:
            action, node = stack.pop()
            result = self.step(action, colors.get(node, 0), len(graph), len(colors))
            if result == 3:
                return "cycle"
            if result not in (1, 2):
                return "invalid"
            colors[node] = result
            if result == 1:
                stack.append((1, node))
                stack.extend((0, dest) for dest in reversed(graph[node]))
        return {0: "ok", 4: "unreachable"}.get(
            self.step(2, 0, len(graph), len(colors)), "invalid")

    def validate(self, source, functions=None):
        lines = []
        for line in source.split(b"\n"):
            tokens = self.reader.scanner.scan(line)
            if not isinstance(tokens, list):
                return "invalid"
            if tokens:
                lines.append(tokens)
        return self.validate_lines(lines, functions)

    def validate_lines(self, lines, functions=None, calls=None, signature=None):
        if len(lines) < 4 or lines[-1] != [(1, b"end")]:
            return "invalid"
        if signature is None:
            signature = self.reader.parse_tokens(lines[0])
        if signature == BAD:
            return "invalid"
        params, output = signature
        blocks = {}
        targets = {}
        for line in lines[1:-1]:
            if line[0] == (1, b"block"):
                if len(line) < 4 or line[1][0] != 1 or line[1][1] in blocks:
                    return "invalid"
                name = line[1][1]
                # Reuse signature grammar for the block's parameter list.
                parsed = self.reader.parse_tokens([(1, b"fn"), *line[1:], (4, b"->"), (1, b"bool")])
                if parsed == BAD:
                    return "invalid"
                statements = []
                blocks[name] = (line, parsed[0], statements)
                targets[name] = (len(blocks), [test_body.descriptor(t) for _, t in parsed[0]])
            elif blocks:
                statements.append(line)
            else:
                return "invalid"
        if b"entry" not in blocks:
            return "invalid"

        graph = {name: [] for name in blocks}
        for name, (header, args, statements) in blocks.items():
            if not statements or any(s[0] != (1, b"let") for s in statements[:-1]):
                return "invalid"
            # Each body gets a fresh local scope. Only entry uses the function ABI.
            expected = params if name == b"entry" else args
            events = [header[0], (1, b"entry"), *header[2:], (10, b"")]
            for statement in statements[:-1]:
                events.extend(statement)
                events.append((10, b""))
            term = statements[-1]
            if term[0] == (1, b"return") and len(term) == 2:
                events.extend([*term, (10, b""), (1, b"end")])
                edge = None
            elif term[0] in ((1, b"jump"), (1, b"branch")):
                def edge(symbols):
                    return self.flow.validate_tokens(term, symbols, targets, graph[name])
            else:
                return "invalid"
            if not self.body.validate_tokens((expected, output), events, functions, edge, calls):
                return "invalid"
        return self.traverse(graph)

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

    def test_topology(self):
        nodes = [b"entry"] + [str(i).encode() for i in range(70)]
        graph = {name: nodes[i+1:i+2] for i, name in enumerate(nodes)}
        self.assertEqual(self.traverse(graph), "ok")
        graph[nodes[-1]] = [nodes[1]]
        self.assertEqual(self.traverse(graph), "cycle")
        self.assertEqual(self.traverse({b"entry": [], b"x": [b"x"]}), "unreachable")
        for event in [(1, 0, 1, 0), (0, 0, 1, 1), (2, 0, 0, 0), (2, 0, 1, 2)]:
            self.assertEqual(self.step(*event), BAD)

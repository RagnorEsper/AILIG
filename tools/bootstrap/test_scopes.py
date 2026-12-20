"""Check native scopes and iterative DFS against the hosted oracle."""
from pathlib import Path
import random
import os
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools.bootstrap import native


class ScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        lib, _ = native.build(cls.root)
        cls.module = native.recognizer(lib)
        cls.graph = cls.module.graph
        cls.reference = native.recognizer(lib, {})
        cls.oracle = cls.reference.graph

    def test_scalar_instruction_types(self):
        def word(text):
            return int.from_bytes(text.encode(), "little")

        for family, tag in (("bool", 1), ("u32", 2), ("u64", 3)):
            unary = {"not": tag}
            binary = {"and": tag, "or": tag}
            if tag != 1:
                binary.update({"xor": tag, "rem": tag, "div.checked": tag, "shl": tag, "shr": tag})
                binary.update(dict.fromkeys(("eq", "lt", "le", "gt", "ge"), 1))
                for suffix in ("checked", "wrapping", "saturating"):
                    for item in ("add", "sub", "mul"):
                        binary[item+"."+suffix] = tag
                    unary["to-u32."+suffix] = 2
                    unary["to-u64."+suffix] = 3
            for item in sorted(set(unary) | set(binary) | {"bad", "and.checked", "not.wrapping"}):
                name, _, mode = item.partition(".")
                rhs = 0 if item in unary else 2 if item in ("shl", "shr") else tag
                result = unary.get(item, binary.get(item))
                for a in (1, 2, 3):
                    for b in (0, 1, 2, 3):
                        for out in (1, 2, 3):
                            types = (word(mode[8:]) << 16) | (100*a + 10*b + out)
                            code = self.graph.body.step(37, word(family), word(mode[:8]), word(name), types)
                            valid = (a, b, out) == (tag, rhs, result)
                            self.assertEqual(bool(code), valid, (family, item, a, b, out))
                            if valid:
                                supported = tag != 2 and (not item.startswith("to-")
                                                           or item == "to-u32.checked")
                                self.assertEqual(code != 1, supported, (family, item))

    def test_native_diagnostics(self):
        def render(descriptor):
            data = bytearray()
            for index in range(9):
                chunk = self.module.step(71, descriptor, index)
                self.assertNotEqual(chunk, (1 << 64) - 1)
                if not chunk:
                    return bytes(data)
                data.extend(chunk.to_bytes(8, "little").rstrip(b"\0"))
            self.fail("unterminated diagnostic")

        for kind, text in enumerate((
            "ok", "invalid", "source exceeds 1 MiB", "cycle", "unreachable",
            "invalid CIR or unsupported bootstrap ABI/operation", "invalid freestanding source",
        )):
            self.assertEqual(render(kind), (text + "\n").encode())
        for line in (1, 9, 10, 99, 100, 999, 1000, 10000, 100000, 1000000, 1048576):
            for offset in (0, 1, 42, 99999, 1048575, 1048576):
                for state in (99, 100, 105, 255):
                    packed = 7 | line << 8 | offset << 29 | state << 50
                    message = f"line {line} byte {offset} scanner {state}\n"
                    self.assertEqual(render(packed), message.encode())

    def test_scanner_cursor(self):
        # Compare all packed event/state pairs before and at the line end.
        for pos in (3, 4):
            for state in range(256):
                valid = state <= 98 or state == 104 or 110 <= state <= 115 or 120 <= state <= 129
                for event in range(256):
                    if not valid:
                        expected = 4
                    elif event == 5:
                        expected = 3
                    else:
                        end = pos + int(event in (0, 3, 4, 6))
                        expected = (end << 3) | (2 if event else int(state == 0))
                        if end > 4 or event > 7:
                            expected = (1 << 64) - 1
                    packed = (pos << 16) | (event << 8) | state
                    self.assertEqual(self.module.step(63, packed, 4), expected, (pos, event, state))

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

    def test_layout(self):
        layout = self.graph.make_layout()
        self.assertFalse(layout.add([]))
        for index in range(128):
            first = index * 7
            self.assertTrue(layout.add([(1, b"fn"), (1, str(index).encode())]))
            self.assertEqual(layout.size(), -1)
            for row in ([(1, b"block")], [(6, b"end")], [(1, b"end"), (1, b"x")],
                        [(1, b"block")], [(6, b"block")], [(1, b"end")]):
                self.assertTrue(layout.add(row))
            self.assertEqual(layout.size(), first + 7)
        for i, header in layout.functions():
            self.assertEqual(header[1][1], str(i // 7).encode())
            self.assertEqual([list(rows) for _, rows in layout.blocks(i)],
                             [[i + 2, i + 3], [i + 5]])
        self.assertFalse(layout.add([(1, b"x" * 1048576)]))
        self.assertEqual(layout.size(), 896)

    def test_body_boundaries(self):
        prefix = b"ailig 0.3\nmodule demo\nprofile pure\n"
        body = (b"export fn a(x:u64) -> u64\nblock entry(x:u64)\n"
                b"jump tail(x)\nblock tail(y:u64)\nreturn y\nend\n")
        second = body.replace(b"export fn a", b"fn b")
        self.assertEqual(self.module.validate(prefix + body + second), "ok")
        for bad in (body[:-4], body + b"end\n", body.replace(b"end", b"end x"),
                    body.replace(b"jump tail(x)\n", b""),
                    body.replace(b"block entry", b"return x\nblock entry"),
                    body.replace(b"block tail", b"block entry"), body + second[:-4]):
            with self.subTest(source=bad):
                self.assertEqual(self.module.validate(prefix + bad), "invalid")

    def test_block_events(self):
        for name in native.COMPONENTS:
            raw = (native.ROOT / "bootstrap" / f"{name}.ailig").read_bytes()
            layouts = []
            for module in (self.reference, self.module):
                status = module.validate(raw, accepted=lambda _, body: layouts.append(body))
                self.assertEqual(status, "ok")
            reference, actual = layouts
            for start, _ in reference.functions():
                for header, rows in reference.blocks(start):
                    with self.subTest(component=name, block=header[1][1]):
                        index = rows.start - 1
                        expected = reference.events(index)
                        self.assertIsNotNone(expected)
                        self.assertEqual(actual.events(index), expected)

    def test_body_without_python_transitions(self):
        source = (b"ailig 0.3\nmodule demo\nprofile pure\n"
                  b"export fn f(x:u8) -> u8\nblock entry(x:u8)\n"
                  b"let n:u8 = 3\nlet z:u8 = u8.add.wrapping x n\nreturn z\nend\n")
        with patch.object(self.graph.body, "validate_tokens", side_effect=AssertionError):
            self.assertEqual(self.module.validate(source), "ok")
            for bad in (source.replace(b"return z", b"return missing"),
                        source.replace(b"= 3", b"= 256"),
                        source.replace(b"let n", b"let x"),
                        source.replace(b"-> u8", b"-> i8")):
                self.assertEqual(self.module.validate(bad), "invalid")

    def test_native_signatures(self):
        types = ["bool", "char", "u8", "i128", "f32", "bytes<12>", "string<1048576>",
                 "bytes<1048577>", "string<>", "u7"]
        for kind in types:
            for args in ("", f"a:{kind}", f"a:u8,ab:{kind}", f"ab:u8,a:{kind}",
                         f"a:u8,a:{kind}", f"long.name.a:{kind},long.name.b:u64"):
                for prefix in ("fn", "export fn", "block"):
                    block = prefix == "block"
                    raw = f"{prefix} f({args})" + ("" if block else f" -> {kind}")
                    with self.subTest(header=raw):
                        tokens = self.module.scan(raw.encode())
                        ref, actual = self.oracle.make_layout(), self.graph.make_layout()
                        self.assertTrue(ref.add(tokens))
                        self.assertTrue(actual.add(tokens))
                        records = self.graph.make_targets() if block else self.module.make_functions()
                        expected = {}
                        ok = ref.declare(0, expected, self.oracle.reader.parse_tokens, block)
                        self.assertEqual(actual.declare(0, records, None, block), ok)
                        self.assertEqual(len(records), len(expected))
                        if ok:
                            self.assertFalse(actual.declare(0, records, None, block))
                            self.assertEqual(records[b"f"], expected[b"f"])

    def test_native_flow(self):
        symbols = {b"flag": 3, b"value": 129, b"other": 130}
        targets = {b"entry": (1, []), b"long.destination": (2, [129, 3]), b"out": (3, [])}
        scope = self.graph.body.make_symbols()
        for name, tag in symbols.items():
            scope[name] = tag
        arms = ["long.destination(value,flag)", "out()", "entry()", "unknown()",
                "long.destination(value)", "long.destination(other,flag)",
                "long.destination(value,missing)", "out(value)", "out(", "out() extra"]
        cases = ["jump " + arm for arm in arms]
        cases.extend(f"branch {cond} then {a} else {b}"
                     for cond in ("flag", "value", "missing") for a in arms for b in arms)
        for line in cases:
            expected = self.oracle.flow.validate(line, symbols, targets)
            layout = self.graph.make_layout()
            for row in (b"fn f() -> u8", b"block entry()", line.encode(), b"end"):
                self.assertTrue(layout.add(self.module.scan(row)))
            index = self.graph.make_targets()
            for name, signature in targets.items():
                index[name] = signature
            edges = self.graph.make_edges(index)
            actual = layout.validate_flow(1, None, scope, index, edges)
            self.assertEqual(actual, expected, line)
            if not actual:
                self.assertEqual(self.graph.finish(edges), "unreachable", line)

    def test_invalid_events(self):
        for statements in ([], [b"return"], [b"return x y"], [b"let y:u8 = 1"],
                           [b"return x", b"jump tail(x)"], [b"jump tail(x)", b"return x"]):
            with self.subTest(statements=statements):
                for graph in (self.oracle, self.graph):
                    layout = graph.make_layout()
                    for line in [b"fn f(x:u8) -> u8", b"block entry(x:u8)", *statements, b"end"]:
                        self.assertTrue(layout.add(self.module.scan(line)))
                    self.assertIsNone(layout.events(1))

    def test_block_cursor(self):
        prefix = (b"ailig 0.3\nmodule demo\nprofile pure\n"
                  b"fn a(x:u64) -> u64\nblock entry(x:u64)\nreturn x\nend\n"
                  b"export fn b(x:u64) -> u64\n")
        tail = b"block tail(y:u64)\nreturn y\n"
        entry = b"block entry(x:u64)\njump tail(x)\n"
        for blocks, expected in ((tail + entry, "ok"), (entry + tail, "ok"),
                              (tail, "invalid"), (entry + entry + tail, "invalid"),
                              (b"block empty()\n" + entry + tail, "invalid"),
                              (tail + entry.replace(b"tail(x)", b"tail()"), "invalid")):
            with self.subTest(blocks=blocks):
                source = prefix + blocks + b"end\n"
                self.assertEqual(self.reference.validate(source), expected)
                self.assertEqual(self.module.validate(source), expected)

    def test_layout_differential(self):
        prefix = b"ailig 0.3\nmodule demo\nprofile pure\n"
        body = (b"export fn a(x:u64) -> u64\nblock entry(x:u64)\n"
                b"jump tail(x)\nblock tail(y:u64)\nreturn y\nend\n")
        rows = (body + body.replace(b"export fn a", b"fn b")).splitlines()
        replacements = rows + [b"block", b"end x", b"jump entry(x)"]
        rng = random.Random(67)
        for _ in range(1000):
            data = rows.copy()
            for _ in range(rng.randrange(4)):
                k = rng.randrange(len(data))
                replacement = rng.choices(replacements, k=rng.randrange(3))
                data[k:k + rng.randrange(2)] = replacement
            source = prefix + b"\n".join(data)
            self.assertEqual(self.module.validate(source), self.reference.validate(source), source)

    def test_records(self):
        functions = self.module.make_functions()
        args = [(b"a", (128, 3)), (b"b"*96, (65535, 2))]
        functions[b"first"] = (args, (8, 4))
        functions[b"empty"] = ([], (0, 1))
        expected = args.copy()
        args.clear()
        for i in range(1024):
            functions[str(i).encode()] = (expected, (8, 4))
        self.assertEqual(len(functions), 1026)
        self.assertEqual(functions[b"first"], (expected, (8, 4)))
        self.assertEqual(functions[b"empty"], ([], (0, 1)))
        self.assertIsNone(functions.get(b"unknown"))
        with self.assertRaises(ValueError):
            functions[b"first"] = ([], (0, 1))
        self.assertEqual(functions[b"first"], (expected, (8, 4)))

    def test_rows(self):
        targets = self.graph.make_targets()
        for i, name in enumerate((b"leaf", b"entry", b"last"), 1):
            targets[name] = (i, [17, 65])
        self.assertEqual(targets[b"entry"], (2, [17, 65]))
        edges = self.graph.make_edges(targets)
        for _ in range(100):
            edges[b"entry"].append(b"leaf")
        edges[b"entry"].append(b"last")
        self.assertEqual(self.graph.finish(edges), "ok")
        self.assertEqual(self.graph.finish(edges), "ok")
        self.assertEqual(self.graph.traverse({b"entry": []}, [b"absent"]), "invalid")

    def test_three_node_walks(self):
        # Every directed three-node graph, including self-loops.
        nodes = [b"entry", b"a", b"b"]
        for mask in range(1 << 9):
            graph = {src: [dst for j, dst in enumerate(nodes) if mask & (1 << (3*i + j))]
                     for i, src in enumerate(nodes)}
            for roots in (nodes[:1], nodes):
                self.assertEqual(self.graph.traverse(graph, roots),
                                 self.oracle.traverse(graph, roots), (mask, roots))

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

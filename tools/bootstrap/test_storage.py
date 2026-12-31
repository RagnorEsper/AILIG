"""Exercise the actual static reader with files, pipes and an optional empty root."""
from copy import deepcopy
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from ailig.canonical import canonical_bytes, canonical_hash
from ailig.structured_linked_module_0_3 import validate_structured_linked_module_0_3
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from tools.bootstrap import native, storage


class ReaderFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.reader = cls.root / "reader"
        lib, _ = native.build(cls.root)
        cls.module = native.recognizer(lib)
        cls.oracle = native.recognizer(lib, {})
        storage.link(cls.root, cls.reader)


class StorageTests(ReaderFixture):
    def test_stack_memory(self):
        from ailig import g_memory_0_4
        from ailig.backends.x86_64_scalar_0_1 import _assembly
        source = (native.ROOT / "ailig/examples/m4_stack_u64.ailig").read_text()
        rows = source.splitlines()
        # Omit the store, or allocate a second independent cell from the load.
        no_store = "\n".join(rows[:9] + rows[10:])
        second = rows[8].replace("cell:", "other:").replace("param:a", "answer:value")
        read = rows[10].replace("answer:", "copy:").replace("cell:value", "other:value")
        release = rows[11].replace("released:", "done:").replace("cell:value", "other:value")
        two = "\n".join(rows[:11] + [second, read, release] + rows[11:]).replace(
            'return {"value":{"source":"answer:value"', 'return {"value":{"source":"copy:value"')
        for text in (source, no_store, two, source.replace("m4.stack", "example.alt")
                     .replace("cell", "slot").replace("\n", "\r\n")):
            with self.subTest(source=text):
                cir = canonical_bytes(g_memory_0_4.compile(text))
                asm, _ = _assembly(cir, terminal_traps=False, entry_symbol="ailig_entry",
                                   split_function=None, partition=None, provider_raw=None,
                                   export_provider=False)
                for mode, data, expected in (("--validate", text.encode(), b"ok\n"),
                                             ("--cir", text.encode(), cir),
                                             ("--check-cir", cir, b"ok\n"),
                                             ("--asm", text.encode(), asm),
                                             ("--asm-cir", cir, asm)):
                    self.assertEqual(subprocess.check_output([self.reader, mode], input=data), expected)

    def test_memory_rejections(self):
        from ailig import g_memory_0_4
        source = (native.ROOT / "ailig/examples/m4_stack_u64.ailig").read_text()
        rows = source.splitlines()
        for text in ("\n".join(rows[:10] + [rows[11], rows[10]] + rows[12:]),
                     "\n".join(rows[:11] + rows[12:]),
                     "\n".join(rows[:12] + [rows[11].replace("released:", "again:")] + rows[12:]),
                     source.replace("param:b", "param:c"), source.replace("param:b", "cell:value"),
                     source.replace("answer:u64", "answer:ref"), source.replace("answer:", "cell:"),
                     source.replace("answer:value", "cell:value"), source.replace("stack\"", "heap\""),
                     source.replace("null", '"unsafe"'), source.replace("endblock", "endblock\njunk")):
            for mode in ("--validate", "--cir", "--asm"):
                with self.subTest(mode=mode, text=text):
                    r = subprocess.run([self.reader, mode], input=text.encode(), capture_output=True)
                    self.assertEqual(r.returncode, 1)
                    self.assertEqual(r.stdout, b"invalid\n" if mode == "--validate" else b"")
        doc = g_memory_0_4.compile(source)
        original = canonical_bytes(doc)
        body = doc["bodies"][0]
        ops = body["blocks"][0]["operations"]
        ops[2], ops[3] = ops[3], ops[2]
        for obj, key in ((body, "body_sha256"), (doc, "memory_module_sha256")):
            del obj[key]
            obj[key] = canonical_hash(obj)
        for data in (original[:-1], original.replace(b"param:b", b"param:a"),
                     original.replace(b"null", b"true"), canonical_bytes(doc)):
            r = subprocess.run([self.reader, "--asm-cir"], input=data, capture_output=True)
            self.assertEqual((r.returncode, r.stdout), (1, b""))

    def test_flat_projection(self):
        from ailig import g_profile_0_4
        from ailig.backends.x86_64_scalar_0_1 import _assembly
        source = (native.ROOT / "ailig/examples/m9_record_copy.ailig").read_text()
        small = source.replace("first:u16,last:u8,middle:u64", "x:u8,y:u16").replace(
            "record.make c a b", "record.make a c")
        for text in (source, small, source.replace("u64", "u32"),
                     source.replace("u16", "u8"), source.replace("arg", "input")):
            with self.subTest(source=text):
                cir = canonical_bytes(g_profile_0_4.compile(text)[2])
                asm, _ = _assembly(cir, terminal_traps=True, entry_symbol="ailig_entry",
                                   split_function=None, partition=None, provider_raw=None,
                                   export_provider=False)
                for mode, data, expected in (("--validate", text.encode(), b"ok\n"),
                                             ("--cir", text.encode(), cir),
                                             ("--check-cir", cir, b"ok\n"),
                                             ("--asm", text.encode(), asm),
                                             ("--asm-cir", cir, asm)):
                    self.assertEqual(subprocess.check_output([self.reader, mode], input=data), expected)

    def test_projection_rejections(self):
        from ailig import g_profile_0_4
        text = (native.ROOT / "ailig/examples/m9_record_copy.ailig").read_text()
        for bad in (text.replace("record.make c a b", "record.make a c b"),
                    text.replace("first:u16", "first:u32"), text.replace("return out", "return arg"),
                    text.replace("record.get a", "record.get b"), text.replace("u8", "u128"),
                    text.replace("last:u8", "first:u8"), text.replace("let b:", "let a:")):
            r = subprocess.run([self.reader, "--asm"], input=bad.encode(), capture_output=True)
            self.assertEqual((r.returncode, r.stdout), (1, b""))
        doc = g_profile_0_4.compile(text)[2]
        body = doc["bodies"][0]
        body["blocks"][0]["operations"][0]["selector"] = "c"
        for obj, key in ((body, "body_sha256"), (doc, "linked_sha256")):
            del obj[key]
            obj[key] = canonical_hash(obj)
        r = subprocess.run([self.reader, "--asm-cir"], input=canonical_bytes(doc), capture_output=True)
        self.assertEqual((r.returncode, r.stdout), (1, b""))

    def test_assembly_abi(self):
        source = """ailig 0.3
module bootstrap.module
profile pure
fn helper(a:u64,b:u64,c:u64,d:u64,e:u64,f:u64,g:u64) -> u64
  block entry(a:u64,b:u64,c:u64,d:u64,e:u64,f:u64,g:u64)
    let n:u64 = u64.add.checked a g
    let r:u64 = u64.rem n b
    return r
end
export fn main(a:u64,b:u64,c:u64) -> u64
  block entry(a:u64,b:u64,c:u64)
    let result:u64 = call helper a b c a b c a
    return result
end
"""
        for op in ("add.checked", "mul.checked", "sub.checked", "add.saturating",
                   "mul.saturating", "sub.saturating", "div.checked", "xor"):
            with self.subTest(op=op):
                raw = source.replace("add.checked", op)
                linked = compile_g_structured_0_3(raw)[2]
                expected = native.assembly("module", linked).encode()
                actual = subprocess.check_output([self.reader, "--asm"], input=raw.encode())
                self.assertEqual(actual, expected)
        # A private helper named like an optional export must remain private.
        private = source.replace("helper", "sharound")
        header, rest = private.split("fn sharound(",1)
        helper, main = rest.split("export fn main(",1)
        private = header + "export fn main(" + main + "fn sharound(" + helper
        expected = native.assembly("module", compile_g_structured_0_3(private)[2]).encode()
        self.assertEqual(subprocess.check_output([self.reader, "--asm"], input=private.encode()), expected)
        self.assertNotIn(b".globl ailig_module_sharound", expected)
        public = private.replace("fn sharound(", "export fn sharound(")
        # This is a seven-argument helper, not the five-argument public ABI.
        result = subprocess.run([self.reader, "--asm"], input=public.encode(), capture_output=True)
        self.assertEqual((result.returncode, result.stdout), (1, b""))
        for bad in (source.replace("bootstrap.module", "unknown"),
                    source.replace("u64", "u32"),
                    source.replace("export fn main", "export fn other")):
            result = subprocess.run([self.reader, "--asm"], input=bad.encode(), capture_output=True)
            self.assertEqual((result.returncode, result.stdout), (1, b""))
        data = canonical_bytes(compile_g_structured_0_3(source)[2])
        result = subprocess.run([self.reader, "--asm-cir"], input=data[:-1], capture_output=True)
        self.assertEqual((result.returncode, result.stdout), (1, b""))

    def test_check_cir(self):
        source = """ailig 0.3
module demo
profile pure
export fn a(x:u64) -> u64
  block entry(x:u64)
    let n:u64 = call b x
    return n
end
fn b(x:u64) -> u64
  block entry(x:u64)
    let flag:bool = u64.eq x x
    branch flag then left(x) else right(x)
  block left(x:u64)
    let n:u64 = 7
    return n
  block right(x:u64)
    return x
end
"""
        linked = compile_g_structured_0_3(source)[2]
        raw = canonical_bytes(linked)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "module.json"
            path.write_bytes(raw)
            self.assertEqual(subprocess.check_output([self.reader, "--check-cir", path]), b"ok\n")

        def reject(data):
            result = subprocess.run([self.reader, "--check-cir"], input=data, capture_output=True)
            self.assertEqual((result.returncode, result.stdout), (1, b"invalid\n"))

        for data in (b"", raw[:-1], raw + b" ", raw.replace(b'"literal":7', b'"literal":8'),
                     b'{"a":1,"a":2}', b"[" * 40 + b"]" * 40, b"{}", b"null",
                     b'{"a":1,}', b'[1,]', b'{"a"1}', b'{"a":}', b'{"b":0,"a":1}',
                     b'{"a":1]', b'[1}', b'{"a":01}', b'{"a":fals}', b'{"a":tru}', b'{"a":nul}',
                     b'{"a":123456789012345678901}', b'{"a":"' + b"x"*129 + b'"}',
                     b'{"a":"bad\x00"}', b'{"a":"bad\\escape"}'):
            reject(data)

        def sign(obj, key):
            obj[key] = canonical_hash({k: v for k, v in obj.items() if k != key})

        # Recompute enclosing identities so invalid semantics reach the verifier.
        for case in ("source", "width", "branch", "cycle", "recursive", "private",
                     "order", "port", "body_hash", "module_hash", "type_hash"):
            with self.subTest(case=case):
                doc = deepcopy(linked)
                a, b = doc["bodies"]
                entry, left, right = b["blocks"]
                term = entry["terminator"]
                if case == "source":
                    right["terminator"]["value"]["source"] = "param:unknown"
                elif case == "width":
                    left["operations"][0]["inputs"][0]["literal"] = 1 << 64
                elif case == "branch":
                    term["false_target"] = term["true_target"]
                elif case == "cycle":
                    term["true_target"] = "entry"
                elif case == "recursive":
                    a["blocks"][0]["operations"][0]["callee"] = "a"
                elif case == "private":
                    doc["entrypoints"] = ["b"]
                elif case == "order":
                    doc["bodies"].reverse()
                elif case == "port":
                    entry["operations"][0]["inputs"][0]["name"] = "wrong"
                elif case in ("module_hash", "type_hash"):
                    api = doc["interface"]
                    if case == "module_hash":
                        api["module_sha256"] = "0" * 64
                    else:
                        api["types"][0]["type_sha256"] = "0" * 64
                        sign(api, "module_sha256")
                    a["interface"] = b["interface"] = api
                for body in doc["bodies"]:
                    sign(body, "body_sha256")
                if case == "body_hash":
                    b["body_sha256"] = "0" * 64
                sign(doc, "linked_sha256")
                with self.assertRaises(ValueError):
                    validate_structured_linked_module_0_3(doc)
                reject(canonical_bytes(doc))

    def test_cir_scalars(self):
        source = (b"ailig 0.3\nmodule demo\nprofile pure\n"
                  b"export fn f(value:u64) -> u64\n  block entry(value:u64)\n"
                  b"    let param:u64 = 18446744073709551615\n"
                  b"    let n:u64 = u64.add.wrapping value param\n    return n\nend\n")
        flag = (b"ailig 0.3\nmodule demo\nprofile pure\n"
                b"export fn f() -> bool\n  block entry()\n"
                b"    let x:bool = true\n    return x\nend\n")
        for raw in (source, flag, flag.replace(b"true", b"false")):
            reference = canonical_bytes(compile_g_structured_0_3(raw.decode())[2])
            self.assertEqual(subprocess.check_output([self.reader, "--cir"], input=raw), reference)
        for raw in (source.replace(b"return n", b"return missing"),
                    source.replace(b"18446744073709551615", b"1").replace(b"u64", b"u8"),
                    source.replace(b"end", b"")):
            result = subprocess.run([self.reader, "--cir"], input=raw, capture_output=True)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, b"")

    def test_standalone_module(self):
        header = "ailig 0.3\nmodule demo\nprofile pure\n"

        def fn(name, dest=None, public=False):
            prefix = "export " if public else ""
            body = f"let z:u8 = call {dest} x\nreturn z" if dest else "return x"
            return f"{prefix}fn {name}(x:u8) -> u8\nblock entry(x:u8)\n{body}\nend\n"

        root = fn("a", public=True)
        cases = [(root, "ok"), (fn("a", "ab", True) + fn("ab"), "ok"),
                 (root + fn("ab", "a", True), "ok"), (fn("a"), "invalid"),
                 (root + root, "invalid"), (fn("ab") + root, "invalid"),
                 (fn("a", "a", True), "cycle"),
                 (root + fn("ab", "b") + fn("b", "ab"), "cycle"),
                 (root.replace("end", "block other(x:u8)\nreturn x\nend"), "unreachable"),
                 (root[:-4], "invalid"), (fn("a", "missing", True), "invalid")]
        for body, expected in cases:
            with self.subTest(body=body):
                source = (header + body).encode()
                self.assertEqual(self.oracle.validate(source), expected)
                result = subprocess.run([self.reader, "--validate"], input=source, capture_output=True)
                self.assertEqual(result.returncode, int(expected != "ok"))
                self.assertEqual(result.stdout, (expected + "\n").encode())

    def test_protocol(self):
        raw = (b"# comment\r\nailig 0.3\r\nmodule demo\n\nprofile pure\n"
               b"export fn f(x:u64) -> u64\nblock entry(x:u64)\nreturn x\nend")
        data = subprocess.check_output([self.reader], input=raw)
        self.assertEqual(storage.parse(self.module, data), "ok")
        self.assertEqual(storage.parse(self.module, data.replace(b"pure", b"test", 1)), "invalid")
        for bad in (b"", data[:15], data[:-1], data + b"x", b"!" + data[1:]):
            with self.assertRaises(ValueError):
                storage.parse(self.module, bad)
        start = 16 + len(raw)
        for pos, value in [(8, 1048577), (12, 0), (start, 0), (start + 16, 1),
                           (start + 4, 5), (start + 4, 8), (start + 8, 0xffffffff),
                           (start + 12, 0), (start + 24, 0), (len(data) - 4, 0xffffffff)]:
            bad = bytearray(data)
            struct.pack_into("<I", bad, pos, value)
            with self.subTest(pos=pos, value=value), self.assertRaises(ValueError):
                storage.parse(self.module, bad)

    def test_token_positions_and_errors(self):
        import random
        rng = random.Random(55)
        whitespace = b" \t\r\v\f"
        prefix = b"ailig 0.3\n"
        for i in range(120):
            pad = bytes(rng.choices(whitespace, k=rng.randrange(9)))
            comment = b"# skipped\n" * rng.randrange(5)
            start = prefix + comment + pad
            line = start.count(b"\n") + 1
            body = rng.choice([b"a,b", b"x->y", b"12,34", b"1a", b"01", b"x\x00", b"ab \xff"])
            raw = start + body + pad + rng.choice([b"", b"\n", b"\r\n"])
            result = subprocess.run([self.reader], input=raw, capture_output=True)
            expected = self.oracle.scan(body)
            with self.subTest(case=i, body=body):
                if isinstance(expected, tuple):
                    error, pos = expected
                    message = f"line {line} byte {len(start)+pos} scanner {error}{os.linesep}".encode()
                    self.assertEqual((result.returncode, result.stdout, result.stderr), (1, b"", message))
                else:
                    self.assertEqual(result.returncode, 0)
                    self.assertEqual(list(storage.lines(result.stdout))[1], expected)
                    records = struct.iter_unpack("<IIII", result.stdout[16 + len(raw) + 16:])
                    offset = len(start)
                    for (_, token), (row, _, at, length) in zip(expected, records, strict=True):
                        self.assertEqual((row, at, length), (line, offset, len(token)))
                        offset += len(token)

    def test_physical_lines(self):
        data = b"\r\n\t# ignored\xff\n  ailig 0.3\r\n\v\f\n\tmodule demo  \n # more\nprofile pure\t"
        binary = subprocess.check_output([self.reader], input=data)
        records = list(struct.iter_unpack("<IIII", binary[16 + len(data):]))
        expected = [(3, b"ailig 0.3"), (5, b"module"), (5, b"demo"), (7, b"profile"), (7, b"pure")]
        self.assertEqual([(line, data[offset:offset+n]) for line, _, offset, n in records], expected)
        for suffix in (b"\n", b"\r\n", b"\n# comment without newline"):
            other = subprocess.check_output([self.reader], input=data + suffix)
            self.assertEqual(binary[16 + len(data):], other[16 + len(data) + len(suffix):])

    def test_source_growth(self):
        raw = (b"ailig 0.3\nmodule demo\nprofile pure\n"
               b"export fn f(a:u64) -> u64\nblock entry(a:u64)\nreturn a\nend\n")
        for boundary in (256, 512, 4096, 1048576):
            for n in (boundary - 1, boundary, boundary + 1):
                with self.subTest(size=n):
                    result = subprocess.run([self.reader, "--validate"],
                                            input=raw.ljust(n, b" "), capture_output=True)
                    expected = (0, b"ok\n") if n <= 1048576 else (2, b"")
                    self.assertEqual((result.returncode, result.stdout), expected)

    def test_boundaries(self):
        raw = b"# test\r\n  ailig 0.3\r\nmodule test\nprofile pure\n"
        data = subprocess.check_output([self.reader], input=raw)
        self.assertEqual(list(storage.lines(data))[0], [(7, b"ailig 0.3")])
        self.assertEqual(storage.parse(self.module, data), "invalid")
        with self.assertRaises(ValueError):
            list(storage.lines(data[:-1]))
        full = raw.ljust(1048576, b" ")
        subprocess.run([self.reader], input=full, stdout=subprocess.DEVNULL, check=True)
        for source, code in [(full+b" ", 2), (b"", 1), (b"ailig 0.4", 1),
                             (raw+b"\0", 1), (raw+b'"unfinished', 1)]:
            result = subprocess.run([self.reader], input=source, capture_output=True)
            self.assertEqual(result.returncode, code)
            self.assertEqual(result.stdout, b"")
        self.assertEqual(subprocess.run([self.reader, self.root / "missing"],
                                        capture_output=True).returncode, 2)


class SourceTests(ReaderFixture):
    # Each large component gets its own CI job. New components automatically
    # participate in the remaining group until explicitly separated.
    separate = ("graphplans", "layoutplans", "controlplans", "decodeplans",
                "lifecycleplans", "module")

    def test_remaining(self):
        for name in native.COMPONENTS:
            if name not in self.separate:
                with self.subTest(component=name):
                    self.check_source(name)

    def check_source(self, name):
        print(f"Checking bootstrap source {name}", flush=True)
        path = native.ROOT / "bootstrap" / f"{name}.ailig"
        data = storage.read(self.reader, path)
        raw = path.read_bytes()
        self.assertEqual(subprocess.check_output([self.reader, "--validate", path]), b"ok\n")
        self.assertEqual(subprocess.check_output([self.reader], input=raw), data)
        expected = [self.module.scan(line.strip()) for line in raw.splitlines()[1:]
                    if line.strip() and not line.lstrip().startswith(b"#")]
        self.assertEqual(list(storage.lines(data))[1:], expected)
        self.assertEqual(storage.parse(self.oracle, data), "ok")
        with patch.object(storage, "lines", side_effect=AssertionError("Python decoder")):
            self.assertEqual(storage.parse(self.module, data), "ok")
            source, linked = storage.compile_file(self.reader, self.module, path)
        self.assertEqual(source, raw)
        reference = canonical_bytes(compile_g_structured_0_3(raw.decode())[2])
        self.assertEqual(canonical_bytes(linked), reference)
        assembly = native.assembly(name, linked).encode()
        self.assertEqual(subprocess.check_output([self.reader, "--asm", path]), assembly)
        self.assertEqual(subprocess.check_output([self.reader, "--asm-cir"], input=reference),
                         assembly)
        self.assertEqual(subprocess.check_output([self.reader, "--check-cir"], input=reference),
                         b"ok\n")
        self.assertEqual(subprocess.check_output([self.reader, "--cir", path]), reference)
        self.assertEqual(linked, storage.compile_file(self.reader, self.oracle, path)[1])
        if os.getenv("AILIG_ISOLATED") == "1":
            with tempfile.TemporaryDirectory() as tmp:
                exe = Path(tmp) / "reader"
                exe.write_bytes(self.reader.read_bytes())
                exe.chmod(0o755)
                got = subprocess.check_output(["unshare", "-Ur", "--", "chroot",
                                               tmp, "/reader"], input=raw)
                self.assertEqual(got, data)
                command = ["unshare", "-Ur", "--", "chroot", tmp, "/reader", "--validate"]
                self.assertEqual(subprocess.check_output(command, input=raw), b"ok\n")
                command[-1] = "--cir"
                self.assertEqual(subprocess.check_output(command, input=raw), reference)
                command[-1] = "--asm"
                self.assertEqual(subprocess.check_output(command, input=raw), assembly)
                command[-1] = "--asm-cir"
                self.assertEqual(subprocess.check_output(command, input=reference), assembly)
                command[-1] = "--check-cir"
                self.assertEqual(subprocess.check_output(command, input=reference), b"ok\n")


def source_test(name):
    def test(self):
        self.check_source(name)
    return test


for component in SourceTests.separate:
    setattr(SourceTests, f"test_{component}", source_test(component))

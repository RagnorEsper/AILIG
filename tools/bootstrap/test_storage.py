"""Exercise the actual static reader with files, pipes and an optional empty root."""
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from ailig.canonical import canonical_bytes
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from tools.bootstrap import native, storage


class StorageTests(unittest.TestCase):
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

    def test_sources(self):
        for name in native.COMPONENTS:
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

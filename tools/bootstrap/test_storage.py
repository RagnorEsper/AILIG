"""Exercise the actual static reader with files, pipes and an optional empty root."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools.bootstrap import native, storage


class StorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.reader = cls.root / "reader"
        cls.module = native.recognizer(native.build(cls.root)[0])
        storage.link(cls.root, cls.reader)

    def test_sources(self):
        for name in native.COMPONENTS:
            path = native.ROOT / "bootstrap" / f"{name}.ailig"
            data = storage.read(self.reader, path)
            raw = path.read_bytes()
            self.assertEqual(subprocess.check_output([self.reader], input=raw), data)
            expected = [self.module.scan(line.strip()) for line in raw.splitlines()[1:]
                        if line.strip() and not line.lstrip().startswith(b"#")]
            self.assertEqual(list(storage.lines(data))[1:], expected)
            self.assertEqual(storage.parse(self.module, data), "ok")
            if os.getenv("AILIG_ISOLATED") == "1":
                with tempfile.TemporaryDirectory() as tmp:
                    exe = Path(tmp) / "reader"
                    exe.write_bytes(self.reader.read_bytes())
                    exe.chmod(0o755)
                    got = subprocess.check_output(["unshare", "-Ur", "--", "chroot",
                                                   tmp, "/reader"], input=raw)
                    self.assertEqual(got, data)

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

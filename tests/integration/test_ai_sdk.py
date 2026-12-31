"""Cross-implementation checks against the built Rust backend."""
import os
from pathlib import Path
import unittest

from ailig.canonical import canonical_hash
from ailig.g_parser import compile_g
from ailig.validator import validate_module
from ailig_ai_sdk import BackendError, Client

ROOT = Path(__file__).resolve().parents[2]
BIN = os.environ.get("AILIG_SDK_BIN", str(ROOT / "ailig/validator-rs/target/debug" /
                                         ("ailig-ai-sdk.exe" if os.name == "nt" else "ailig-ai-sdk")))
SOURCE = "ailig 0.1\nmodule tests.api\nprofile pure\nlet left:i32 = 20\nlet right:i32 = 22\nlet answer:i32 = arith.add left right\nreturn answer\n"


class SDKTests(unittest.TestCase):
    def setUp(self):
        self.client = Client(BIN)

    def test_capabilities(self):
        result = self.client.capabilities()
        self.assertEqual(result["operations"], ["capabilities", "check"])
        self.assertFalse(result["execution"])
        self.assertFalse(result["mutation"])

    def test_python_rust_identity(self):
        for source in [SOURCE, SOURCE.replace("20", "-7"), SOURCE.replace("tests.api", "tests.other")]:
            with self.subTest(source=source):
                module = compile_g(source, source_name="sdk-input")
                validate_module(module)
                response = self.client.check(source)
                self.assertEqual(response["status"], "success")
                self.assertEqual(response["canonical_sha256"], canonical_hash(module))

    def test_structured_diagnostic(self):
        result = self.client.check(SOURCE.replace("left right", "missing right"))
        self.assertEqual(result["status"], "invalid")
        self.assertEqual(result["details"]["code"], "unknown_value")
        self.assertEqual(result["details"]["line"], 6)

    def test_limits_and_backend_failure(self):
        with self.assertRaises(ValueError):
            self.client.check("é" * 65536)
        with self.assertRaises(BackendError):
            Client(str(ROOT / "missing-validator-executable")).capabilities()


if __name__ == "__main__":
    unittest.main()

"""Run the same functional cases against native recognizers."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools.bootstrap import native, test_body, test_flow, test_graph, test_module, test_scan, test_signature
from tools.bootstrap.lower import compile_tokens
from tools.bootstrap.replay import replay


class NativeTests(unittest.TestCase):
    def test_rebuild(self):
        # Only the initial pass of each build may use the reference parser and emitter.
        from ailig import g_structured_parser_0_3 as reference
        with patch.object(reference, "compile_g_structured_0_3",
                          wraps=reference.compile_g_structured_0_3) as parser:
            with patch.object(native, "assembly", wraps=native.assembly) as emitter:
                report = replay()
        self.assertEqual(emitter.call_count, 2 * len(native.COMPONENTS))
        self.assertEqual(set(report["assembly"]), set(native.COMPONENTS))
        self.assertEqual(parser.call_count, 2 * len(native.COMPONENTS))
        self.assertEqual(len(report["runs"]), 2)
        self.assertEqual(len({h for run in report["runs"] for h in run}), 1)

    def test_rebuild_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            native.build(root)
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-Wl,-z,noexecstack", "tools/bootstrap/test_json.c",
                            root / "bootstrap.o", "-o", root / "test-json"],
                           cwd=native.ROOT, check=True)
            subprocess.run([root / "test-json"], check=True, timeout=15)
            seed = root / "stage1"
            native.storage.link(root, seed)
            from tools.bootstrap.probe_inputs import prepare
            fixtures = root / "probes"
            prepare(fixtures)
            out = root / "clean builds"
            command = ["sh", "tools/bootstrap/rebuild.sh", seed, out]
            subprocess.run(command, cwd=native.ROOT, check=True, timeout=180)
            subprocess.run(["sh", "tools/bootstrap/test_tokens.sh",
                            out / "run1/stage2/bootstrap.o", seed, root / "raw"],
                           cwd=native.ROOT, check=True, timeout=30)
            expected = (out / "run1/stage2/reader").read_bytes()
            self.assertTrue(expected.startswith(b"\x7fELF"))
            for run in ("run1", "run2"):
                for stage in ("stage2", "stage3"):
                    directory = out / run / stage
                    self.assertEqual((directory / "reader").read_bytes(), expected)
                    subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=directory,
                                   check=True, stdout=subprocess.DEVNULL)
                    for script in ("probe", "test_memory", "test_records", "test_buffers", "test_diagnostics", "test_amd64"):
                        subprocess.run(["sh", f"tools/bootstrap/{script}.sh", directory / "reader",
                                        fixtures, directory / script], cwd=native.ROOT,
                                       check=True, timeout=30)
            # An existing directory must never be reused as a clean run.
            self.assertNotEqual(subprocess.run(command, cwd=native.ROOT,
                                               capture_output=True).returncode, 0)

    def test_native_cases(self):
        with tempfile.TemporaryDirectory() as directory:
            lib, _ = native.build(Path(directory))
            module = native.recognizer(lib)
            graph = module.graph
            pairs = [(test_scan.ScanTests, graph.reader.scanner),
                     (test_signature.SignatureTests, graph.reader),
                     (test_flow.FlowTests, graph.flow), (test_body.BodyTests, graph.body),
                     (test_graph.GraphTests, graph), (test_module.ModuleTests, module)]
            for case, component in pairs:
                for method in unittest.defaultTestLoader.getTestCaseNames(case):
                    with self.subTest(case=case.__name__, method=method):
                        test = case(method)
                        # Inject the native callbacks instead of compiling the two oracles.
                        vars(test).update(vars(component))
                        if case is test_body.BodyTests:
                            test.validate_module = module.validate
                        test.setUp()
                        getattr(test, method)()

    def test_lowering(self):
        source = b"""ailig 0.3
# scalar diagnostic fixture
module check
profile pure
export fn f(value:u64) -> u64
  block entry(value:u64)
    let param:u64 = 3
    let n:u64 = u64.add.wrapping value param
    return n
end
"""
        from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
        with tempfile.TemporaryDirectory() as directory:
            module = native.recognizer(native.build(Path(directory))[0])
            self.assertEqual(compile_tokens(module, source), compile_g_structured_0_3(source.decode())[2])
            with self.assertRaises(ValueError):
                compile_tokens(module, source.replace(b"return n", b"return unknown"))
            with self.assertRaises(ValueError):
                compile_tokens(module, source.replace(b"u64", b"u8"))

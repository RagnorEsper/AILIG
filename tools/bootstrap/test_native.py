"""Run the same functional cases against native recognizers."""
from pathlib import Path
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

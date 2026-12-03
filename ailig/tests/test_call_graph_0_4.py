import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from ailig.call_graph_0_4 import validate
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.structured_linked_execution_requirements_0_3 import build_structured_linked_execution_requirements_0_3
from ailig.structured_linked_executor_0_3 import execute_structured_linked_module_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.validator import ValidationError,canonical_bytes

BIN=Path(__file__).parents[1]/"validator-rs/target/debug"/("ailig-validator.exe" if os.name=="nt" else "ailig-validator")


def source_chain(count, indirect=False):
    source="ailig 0.3\nmodule stack.chain\nprofile pure\n"
    for i in range(count):
        source+=("export " if i==0 else "")+f"fn f{i:04d}(value:u64) -> u64\n  block entry(value:u64)\n"
        if i+1<count:
            if indirect:
                source+="    let index:u32 = 0\n"+f"    let result:u64 = call.table f{i+1:04d} index value\n"
            else:source+=f"    let result:u64 = call f{i+1:04d} value\n"
            source+="    return result\nend\n"
        else:source+="    return value\nend\n"
    return source


class CallGraphTests(unittest.TestCase):
    def native(self,command,source,*args):
        self.assertTrue(BIN.is_file())
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"source.json";path.write_bytes(source.encode("utf-8") if isinstance(source,str) else canonical_bytes(source))
            return subprocess.run([str(BIN),command,str(path),*args],capture_output=True,timeout=30)

    def test_boundary_executes_and_one_more_frame_is_rejected(self):
        for indirect in (False,True):
            source=source_chain(64,indirect)
            interface,_,linked=compile_g_structured_0_3(source)
            result=self.native("compile-g-structured-0.3",source)
            self.assertEqual(0,result.returncode,result.stderr.decode())
            requirements=build_structured_linked_execution_requirements_0_3(linked)
            self.assertEqual(64,requirements["entrypoints"][0]["call_depth"])
            rust=self.native("derive-structured-linked-requirements-0.3",linked)
            self.assertEqual(0,rust.returncode,rust.stderr.decode())
            self.assertEqual(canonical_bytes(requirements),canonical_bytes(json.loads(rust.stdout)))
            identity=next(t["type_sha256"] for t in interface["types"] if t["type"]=={"kind":"primitive","name":"u64"})
            arguments=[{"type_sha256":identity,"value":7}]
            limits=build_structured_linked_execution_limits_0_3(64,1000,1000,1024,8192)
            execution=execute_structured_linked_module_0_3(linked,"f0000",arguments,limits)
            self.assertEqual(7,execution["result"]["value"])
            with tempfile.TemporaryDirectory() as directory:
                paths=[Path(directory)/name for name in ("linked.json","arguments.json","limits.json")]
                for path,data in zip(paths,(linked,arguments,limits)):path.write_bytes(canonical_bytes(data))
                native=subprocess.run([str(BIN),"execute-structured-linked-bounded-0.3",str(paths[0]),"f0000",str(paths[1]),str(paths[2])],capture_output=True,timeout=30)
                self.assertEqual(0,native.returncode,native.stderr.decode())
                self.assertEqual(canonical_bytes(execution),canonical_bytes(json.loads(native.stdout)))

            source=source_chain(65,indirect)
            with self.assertRaisesRegex(BoundedSyntaxError,"call depth exceeds 64"):compile_g_structured_0_3(source)
            result=self.native("compile-g-structured-0.3",source)
            self.assertNotEqual(0,result.returncode)
            self.assertIn("call depth exceeds 64",result.stderr.decode())

    def test_large_graph_does_not_recurse_in_python_validator(self):
        graph={f"f{i:05d}": {f"f{i+1:05d}"} for i in range(10000)}
        graph["f10000"]=set()
        with self.assertRaisesRegex(ValidationError,"call depth exceeds 64"):validate(graph)
        graph["f10000"]={"f00000"}
        with self.assertRaisesRegex(ValidationError,"acyclic"):validate(graph)
        self.assertEqual({"a":2,"b":1},validate({"a":{"b"},"b":set()}))
        with self.assertRaisesRegex(ValidationError,"missing"):validate({"a":{"absent"}})

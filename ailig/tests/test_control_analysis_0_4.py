import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from ailig import g_profile_0_4 as frontend
from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.structured_linked_execution_requirements_0_3 import build_structured_linked_execution_requirements_0_3
from ailig.structured_execution_requirements_0_3 import build_structured_execution_requirements_0_3
from ailig.structured_linked_executor_0_3 import execute_structured_linked_module_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.validator import ValidationError,canonical_bytes

ROOT=Path(__file__).parents[1]
BIN=ROOT/"validator-rs/target/debug"/("ailig-validator.exe" if os.name=="nt" else "ailig-validator")


def chain(functions,blocks,cycle=False,twice=False):
    source="ailig 0.4\nmodule analysis.chain\nprofile pure\n"
    for f in range(functions):
        source+=("export " if f==0 else "")+f"fn f{f:04d}(value:u64) -> u64\n"
        for b in range(blocks):
            name="entry" if b==0 else f"b{b:04d}"
            source+=f"  block {name}(value:u64)\n"
            if b+1<blocks:source+=f"    jump b{b+1:04d}(value)\n"
            elif cycle:source+="    jump entry(value)\n"
            elif f+1<functions:
                source+=f"    let result:u64 = call f{f+1:04d} value\n"
                if twice:source+=f"    let other:u64 = call f{f+1:04d} value\n"
                source+="    return result\n"
            else:source+="    return value\n"
        source+="end\n"
    return source


class ControlAnalysisTests(unittest.TestCase):
    def native(self,command,value,*args):
        self.assertTrue(BIN.is_file())
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"input.json";path.write_bytes(value.encode("utf-8") if isinstance(value,str) else canonical_bytes(value))
            return subprocess.run([str(BIN),command,str(path),*args],capture_output=True,timeout=30)

    def check_case(self,functions,blocks):
        source=chain(functions,blocks)
        interface,bodies,module=frontend.compile(source)
        native=self.native("compile-g-profile-0.4",source)
        self.assertEqual(0,native.returncode,native.stderr.decode())
        self.assertEqual(module["linked_sha256"],json.loads(native.stdout)["linked"]["linked_sha256"])
        requirements=build_structured_linked_execution_requirements_0_3(module)
        native=self.native("derive-structured-linked-requirements-0.3",module)
        self.assertEqual(0,native.returncode,native.stderr.decode())
        self.assertEqual(canonical_bytes(requirements),canonical_bytes(json.loads(native.stdout)))
        row=requirements["entrypoints"][0]
        self.assertEqual((functions,functions-1,functions*blocks+functions-1),(row["call_depth"],row["max_operations"],row["max_trace_entries"]))
        identity=next(t["type_sha256"] for t in interface["types"] if t["type"]=={"kind":"primitive","name":"u64"})
        arguments=[{"type_sha256":identity,"value":7}]
        limits=build_structured_linked_execution_limits_0_3(64,128,8192,1024,8192)
        result=execute_structured_linked_module_0_3(module,"f0000",arguments,limits)
        self.assertEqual(7,result["result"]["value"])
        with tempfile.TemporaryDirectory() as directory:
            a=Path(directory)/"args.json";a.write_bytes(canonical_bytes(arguments))
            l=Path(directory)/"limits.json";l.write_bytes(canonical_bytes(limits))
            native=self.native("execute-structured-linked-bounded-0.3",module,"f0000",str(a),str(l))
            self.assertEqual(0,native.returncode,native.stderr.decode())
            self.assertEqual(canonical_bytes(result),canonical_bytes(json.loads(native.stdout)))
        if functions==1:
            py=build_structured_execution_requirements_0_3(bodies["f0000"])
            native=self.native("derive-structured-requirements-0.3",bodies["f0000"])
            self.assertEqual(0,native.returncode,native.stderr.decode())
            self.assertEqual(canonical_bytes(py),canonical_bytes(json.loads(native.stdout)))

    def test_thousands_of_blocks_without_recursive_analysis(self):self.check_case(1,2048)
    def test_composed_call_and_cfg_depth_uses_bounded_host_stack(self):self.check_case(32,32)

    def test_deep_cycle_and_unreachable_block_are_controlled_errors(self):
        valid=chain(1,2048)
        dead=valid[:-4]+"  block zzdead(value:u64)\n    jump zzdead(value)\nend\n"
        for source,word in ((chain(1,2048,True),"acyclic"),(dead,"reachable")):
            with self.assertRaisesRegex((BoundedSyntaxError,ValidationError),word):frontend.compile(source)
            native=self.native("compile-g-profile-0.4",source)
            self.assertNotEqual(0,native.returncode)
            self.assertIn(word,native.stderr.decode())
            self.assertNotIn("panicked",native.stderr.decode())

    def test_exponential_call_cost_cannot_overflow_or_wrap_metrics(self):
        _,_,module=frontend.compile(chain(64,1,twice=True))
        with self.assertRaisesRegex(ValidationError,"u64"):build_structured_linked_execution_requirements_0_3(module)
        native=self.native("derive-structured-linked-requirements-0.3",module)
        self.assertNotEqual(0,native.returncode)
        self.assertIn("u64",native.stderr.decode());self.assertNotIn("panicked",native.stderr.decode())

    def test_unreachable_function_cost_is_not_an_entrypoint_requirement(self):
        source=chain(64,1,twice=True).replace("export fn f0000","fn f0000")+"""export fn zzsafe(value:u64) -> u64
  block entry(value:u64)
    return value
end
"""
        _,_,module=frontend.compile(source)
        requirements=build_structured_linked_execution_requirements_0_3(module)
        row=requirements["entrypoints"][0]
        self.assertEqual(("zzsafe",1,0,1),(row["name"],row["call_depth"],row["max_operations"],row["max_trace_entries"]))
        native=self.native("derive-structured-linked-requirements-0.3",module)
        self.assertEqual(0,native.returncode,native.stderr.decode())
        self.assertEqual(canonical_bytes(requirements),canonical_bytes(json.loads(native.stdout)))

    def test_large_array_arity_is_checked_before_name_allocation(self):
        source="""ailig 0.4
module analysis.array
profile pure
export fn main() -> array<u64,18446744073709551615>
  block entry()
    let one:u64 = 1
    let array:array<u64,18446744073709551615> = array.make
    return array
end
"""
        with patch("ailig.structured_control_flow_0_3.range",side_effect=AssertionError("must not expand mismatched declared length"),create=True) as allocations:
            with self.assertRaises((BoundedSyntaxError,ValidationError)):frontend.compile(source)
            allocations.assert_not_called()
        native=self.native("compile-g-profile-0.4",source)
        self.assertNotEqual(0,native.returncode)
        self.assertNotIn("panicked",native.stderr.decode())

    def test_unrepresentable_value_width_is_rejected_without_missing_map_panic(self):
        source="""ailig 0.4
module analysis.width
profile pure
export fn main(value:array<u128,18446744073709551615>) -> array<u128,18446744073709551615>
  block entry(value:array<u128,18446744073709551615>)
    return value
end
"""
        _,bodies,module=frontend.compile(source)
        for derive,command,value in ((build_structured_linked_execution_requirements_0_3,"derive-structured-linked-requirements-0.3",module),(build_structured_execution_requirements_0_3,"derive-structured-requirements-0.3",bodies["main"])):
            with self.assertRaisesRegex(ValidationError,"u64"):derive(value)
            native=self.native(command,value)
            self.assertNotEqual(0,native.returncode)
            self.assertIn("u64",native.stderr.decode());self.assertNotIn("panicked",native.stderr.decode())

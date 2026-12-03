from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from ailig import recursive_graph_0_4 as graph, g_profile_0_4 as profiles
from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3,format_g_structured_0_3
from ailig.g_structured_source_map_0_3 import build_g_structured_source_map_0_3
from ailig.g_structured_transaction_0_3 import run_g_structured_transaction_0_3
from ailig.structured_executor_0_3 import execute_structured_function_body_0_3
from ailig.structured_linked_execution_requirements_0_3 import build_structured_linked_execution_requirements_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.validator import ValidationError,canonical_bytes

ROOT=Path(__file__).parents[1]
BIN=ROOT/"validator-rs/target/debug"/("ailig-validator.exe" if os.name=="nt" else "ailig-validator")
SOURCE=(ROOT/"examples/recursive_graph_cycle.ailig").read_text(encoding="utf-8")
LIMITS=build_structured_linked_execution_limits_0_3(8,100,100,8192,16384)
SPEC={"kind":"graph","name":"node","capacity":4,"body":{"kind":"record","fields":[{"name":"next","type":{"kind":"option","value":{"kind":"graph-edge"}}},{"name":"value","type":{"kind":"primitive","name":"u64"}}]}}
NODE={"next":{"case":"none"},"value":7}


class RecursiveGraphTests(unittest.TestCase):
    def native(self,command,value,*args):
        self.assertTrue(BIN.is_file(),"native conformance binary required")
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"input.json";path.write_bytes(value.encode("utf-8") if isinstance(value,str) else canonical_bytes(value))
            return subprocess.run([str(BIN),command,str(path),*args],capture_output=True,timeout=30)

    def both(self,source=SOURCE,arguments=None):
        arguments=[] if arguments is None else arguments
        py=run_g_structured_transaction_0_3(source,"graph","main",arguments,LIMITS)
        rust=self.native("run-g-structured-transaction-0.3",source,"graph","main",json.dumps(arguments),json.dumps(LIMITS))
        self.assertEqual(0,rust.returncode,rust.stderr.decode())
        self.assertEqual(canonical_bytes(py),canonical_bytes(json.loads(rust.stdout)))
        return py

    def test_cycle_constructed_in_source_and_cross_runtime(self):
        result=self.both();self.assertEqual("succeeded",result["status"],result)
        self.assertEqual(7,result["execution"]["receipt"]["result"]["value"])
        # The trace is finite data with an index, never a cyclic host JSON object.
        encoded=canonical_bytes(result)
        self.assertIn(b'"index":0',encoded)
        for name in ("bool","u64","address","nodes"):
            with self.subTest(name=name):self.assertEqual("succeeded",self.both(SOURCE.replace("graph<4,node,","graph<4,"+name+","))["status"])

    def test_zero_length_edge_array_can_be_constructed_without_fabricated_reference(self):
        source="""ailig 0.3
module graph.emptyedges
profile pure
alias nodes = graph<4,node,record<edges:array<edge,0>,value:u64>>
alias refs = array<graphref<nodes>,0>
alias view = graphview<nodes>
export fn main() -> u32
  block entry()
    let empty:nodes = graph.empty
    let edges:refs = array.make
    let value:u64 = 7
    let node:view = record.make edges value
    let graph:nodes = graph.append empty node
    let size:u32 = graph.length graph
    return size
end
"""
        result=self.both(source)
        self.assertEqual("succeeded",result["status"])
        self.assertEqual(1,result["execution"]["receipt"]["result"]["value"])

    def test_variant_graph_with_shared_and_cyclic_edges(self):
        source="""ailig 0.3
module graph.expression
profile pure
alias expressions = graph<4,expression,variant<branch:tuple<edge,edge>,leaf:u64>>
alias view = graphview<expressions>
alias cursor = graphref<expressions>
export fn main(graph:expressions) -> bool
  block entry(graph:expressions)
    let index:u32 = 2
    let reference:cursor = graph.ref graph index
    let node:view = graph.get graph reference
    let branch:bool = variant.is-case branch node
    return branch
end
"""
        interface,_,_=compile_g_structured_0_3(source)
        identity=next(t["type_sha256"] for t in interface["types"] if t["type"]["kind"]=="graph")
        arguments=[{"type_sha256":identity,"value":{"nodes":[{"case":"leaf","value":10},{"case":"branch","value":[{"index":0},{"index":0}]},{"case":"branch","value":[{"index":1},{"index":2}]}]}}]
        result=self.both(source,arguments)
        self.assertEqual("succeeded",result["status"])
        self.assertTrue(result["execution"]["receipt"]["result"]["value"])
        arguments[0]["value"]["nodes"][2]["value"][1]["index"]=3
        result=self.both(source,arguments)
        self.assertEqual("failed",result["status"])

    def test_graph_names_cannot_spoof_primitives_or_unsupported_lowering(self):
        source=SOURCE.replace("graph<4,node,","graph<4,i64,").replace("    let zero:u32 = 0","    let invalid:nodes = arith.add first first\n    let zero:u32 = 0")
        with self.assertRaises(BoundedSyntaxError):compile_g_structured_0_3(source)
        self.assertNotEqual(0,self.native("compile-g-structured-0.3",source).returncode)
        from ailig.typed_function_body_0_3 import validate_typed_function_body_0_3
        from ailig.structured_memory_binding_0_3 import validate_structured_memory_binding_0_3
        from ailig.validator import canonical_hash
        interface,_,module=compile_g_structured_0_3(SOURCE)
        body={"schema":"ailig.typed-function-body/0.3","interface":interface,"function":"main","parameters":[],"operations":[],"read_only":True}
        body["body_sha256"]=canonical_hash(body)
        with self.assertRaisesRegex(ValidationError,"require linked executor"):validate_typed_function_body_0_3(body)
        native=self.native("execute-bounded-body-0.3",body,"[]","8192")
        self.assertNotEqual(0,native.returncode);self.assertIn("require linked executor",native.stderr.decode())
        binding={"schema":"ailig.structured-memory-binding/0.3","module":module,"access_plan":{},"placements":[],"read_only":True}
        binding["binding_sha256"]=canonical_hash(binding)
        with self.assertRaisesRegex(ValidationError,"no temporal memory lowering"):validate_structured_memory_binding_0_3(binding)
        native=self.native("validate-structured-memory-binding-0.3",binding)
        self.assertNotEqual(0,native.returncode);self.assertIn("no temporal memory lowering",native.stderr.decode())

    def test_type_identity_includes_binding_name_capacity_and_shape(self):
        identity=build_language_type_descriptor_0_3("pure",SPEC)["type_sha256"]
        for change in ({"name":"other"},{"capacity":5},{"body":{"kind":"record","fields":[{"name":"next","type":{"kind":"graph-edge"}}]}}):
            node={**deepcopy(SPEC),**change}
            self.assertNotEqual(identity,build_language_type_descriptor_0_3("pure",node)["type_sha256"])
        self.assertNotEqual(identity,build_language_type_descriptor_0_3("pure",graph.reference_type(SPEC))["type_sha256"])

    def test_immutable_updates_sharing_and_dangling_edges(self):
        original={"nodes":[deepcopy(NODE),deepcopy(NODE)]};saved=deepcopy(original)
        reference={"index":1}
        value={"next":{"case":"some","value":reference},"value":99}
        result=graph.execute("graph.set",{"graph":original,"node":value,"reference":{"index":0}},SPEC)
        self.assertEqual(saved,original)
        self.assertEqual(99,result["nodes"][0]["value"])
        graph.validate_value(result,SPEC)
        result["nodes"][1]["next"]={"case":"some","value":{"index":1}}
        graph.validate_value(result,SPEC) # shared/cyclic indices remain finite
        for bad in (True,-1,4,4294967295):
            with self.assertRaises(ValidationError):graph.validate_value({"index":bad},graph.reference_type(SPEC))
        bad=deepcopy(result);bad["nodes"][0]["next"]["value"]["index"]=3
        with self.assertRaisesRegex(ValidationError,"dangling"):graph.validate_value(bad,SPEC)
        self.assertEqual(saved,original)

    def test_runtime_bounds_fail_without_publishing_partial_state(self):
        for source in (SOURCE.replace("graph.ref first zero","graph.ref empty zero"),SOURCE.replace("let zero:u32 = 0","let zero:u32 = 4"),SOURCE.replace("graph<4,node,","graph<1,node,").replace("let zero:u32 = 0","let full:nodes = graph.append first node\n    let zero:u32 = 0")):
            result=self.both(source);self.assertEqual("failed",result["status"])

    def test_source_roundtrip_maps_and_all_profiles(self):
        for source in (SOURCE,SOURCE.replace("\n","\r\n")):
            formatted=format_g_structured_0_3(source)
            self.assertEqual(compile_g_structured_0_3(source),compile_g_structured_0_3(formatted))
            self.assertEqual(formatted,self.native("format-g-structured-0.3",source).stdout.decode())
            mapping=build_g_structured_source_map_0_3(source,"graph.ailig")
            native=self.native("map-g-structured-0.3",source,"graph.ailig")
            self.assertEqual(0,native.returncode,native.stderr.decode())
            self.assertEqual(canonical_bytes(mapping),canonical_bytes(json.loads(native.stdout)))
        for profile in profiles.PROFILES:
            text=SOURCE.replace("ailig 0.3","ailig 0.4",1).replace("profile pure","profile "+profile,1)
            interface,bodies,module=profiles.compile(text)
            native=self.native("compile-g-profile-0.4",text)
            self.assertEqual(0,native.returncode,native.stderr.decode())
            self.assertEqual(canonical_bytes({"interface":interface,"bodies":bodies,"linked":module}),canonical_bytes(json.loads(native.stdout)))
            outcome=self.native("run-g-profile-0.4",text,"main","[]",json.dumps(LIMITS))
            self.assertEqual(0,outcome.returncode,outcome.stderr.decode());self.assertEqual("succeeded",json.loads(outcome.stdout)["status"])

    def test_invalid_type_binders_and_mismatched_ports_are_rejected(self):
        for old,new in (("graph<4,node,","graph<0,node,"),("graph<4,node,","graph<65,node,"),("graphref<nodes>","graphref<graph<3,node,record<next:option<edge>,value:u64>>>"),("graph<4,node,record<next:option<edge>,value:u64>>","graph<4,node,edge>"),("graphref<nodes>","edge"),("graph.ref first zero","graph.ref first value")):
            source=SOURCE.replace(old,new)
            with self.subTest(change=new):
                with self.assertRaises((BoundedSyntaxError,ValidationError)):compile_g_structured_0_3(source)
                self.assertNotEqual(0,self.native("compile-g-structured-0.3",source).returncode)
        for changed in ({**SPEC,"extra":1},{**SPEC,"capacity":True},{**SPEC,"body":{"kind":"graph-edge"}},{**SPEC,"body":{"kind":"record","fields":[{"name":"large","type":{"kind":"array","length":257,"element":{"kind":"graph-edge"}}}]}}):
            with self.assertRaises(ValidationError):build_language_type_descriptor_0_3("pure",changed)

    def test_linked_structure_walk_across_epochs_and_cycle_cancellation(self):
        from ailig import g_epoch_0_4 as frontend, structured_epoch_0_4 as epoch
        source=(ROOT/"examples/recursive_graph_walk.ailig").read_text(encoding="utf-8")
        module=frontend.lower(source)[3]
        body=next(b for b in module["bodies"] if b["function"]=="step")
        identity=body["blocks"][0]["parameters"][0]["type_sha256"]
        limits=build_structured_linked_execution_limits_0_3(4,32,32,1024,2048)
        for cyclic in (False,True):
            nodes=[{"next":{"case":"some","value":{"index":1}},"value":0 if cyclic else 1},
                   {"next":{"case":"some","value":{"index":2}},"value":0 if cyclic else 2},
                   {"next":{"case":"some","value":{"index":0}} if cyclic else {"case":"none"},"value":0 if cyclic else 3}]
            arguments=[{"type_sha256":identity,"value":{"current":{"case":"some","value":{"index":0}},"graph":{"nodes":nodes},"total":0}}]
            program=frontend.compile(source,arguments,limits)
            native=self.native("compile-g-epoch-0.4",source,json.dumps(arguments),json.dumps(limits))
            self.assertEqual(0,native.returncode,native.stderr.decode())
            self.assertEqual(canonical_bytes(program),canonical_bytes(json.loads(native.stdout)))
            current=epoch.start(program)
            sizes=[]
            for index in range(32 if cyclic else 3):
                result=epoch.execute_epoch(program,current,current["checkpoint_sha256"])
                with tempfile.TemporaryDirectory() as directory:
                    checkpoint=Path(directory)/"checkpoint.json";checkpoint.write_bytes(canonical_bytes(current))
                    native=self.native("execute-loop-epoch-0.4",canonical_bytes(program).decode(),str(checkpoint),current["checkpoint_sha256"])
                    self.assertEqual(0,native.returncode,native.stderr.decode())
                    self.assertEqual(canonical_bytes(result),canonical_bytes(json.loads(native.stdout)))
                current=result["checkpoint"];sizes.append(len(canonical_bytes(current)))
            if cyclic:
                self.assertEqual("yielded",result["status"])
                self.assertLess(max(sizes),4096)
                cancelled=epoch.execute_epoch(program,current,current["checkpoint_sha256"],True)
                self.assertEqual(("cancelled",0),(cancelled["status"],cancelled["steps"]))
            else:
                self.assertEqual("completed",result["status"])
                self.assertEqual(6,current["arguments"][0]["value"]["total"])

    def test_scoped_public_binding_schema_and_cyclic_host_input(self):
        from jsonschema import Draft202012Validator
        schema=json.loads((ROOT/"schemas/recursive-graph-type-0.4.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema);validator=Draft202012Validator(schema)
        validator.validate(SPEC);validator.validate(graph.reference_type(SPEC))
        self.assertTrue(list(validator.iter_errors({"kind":"graph-edge"})))
        bad=deepcopy(SPEC);bad["body"]["fields"][0]["extra"]=True
        self.assertTrue(list(validator.iter_errors(bad)))
        body={"kind":"record","fields":[]};body["fields"].append({"name":"bad","type":body})
        with self.assertRaises(ValidationError):build_language_type_descriptor_0_3("pure",{**SPEC,"body":body})

    def test_costs_and_unsupported_standalone_path_fail_closed(self):
        _,bodies,module=compile_g_structured_0_3(SOURCE)
        requirements=build_structured_linked_execution_requirements_0_3(module)
        native=self.native("derive-structured-linked-requirements-0.3",module)
        self.assertEqual(0,native.returncode,native.stderr.decode())
        self.assertEqual(canonical_bytes(requirements),canonical_bytes(json.loads(native.stdout)))
        self.assertGreater(requirements["entrypoints"][0]["peak_live_value_bytes"],3*graph.width(SPEC))
        with self.assertRaisesRegex(ValidationError,"require linked executor"):execute_structured_function_body_0_3(bodies["main"],[])

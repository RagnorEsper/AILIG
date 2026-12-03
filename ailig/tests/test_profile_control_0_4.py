from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from ailig import g_epoch_0_4 as frontend, structured_epoch_0_4 as epoch
from ailig.g_profile_0_4 import PROFILES
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.structured_linked_module_0_3 import validate_structured_linked_module_0_3
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.typed_module_0_3 import build_typed_module_interface_0_3
from ailig.validator import ValidationError,canonical_bytes,canonical_hash

ROOT=Path(__file__).parents[1]
BIN=ROOT/"validator-rs/target/debug"/("ailig-validator.exe" if os.name=="nt" else "ailig-validator")
LIMITS=build_structured_linked_execution_limits_0_3(8,128,128,1024,4096)


def source(profile):
    text=(ROOT/"examples/recursive_graph_walk.ailig").read_text(encoding="utf-8")
    text=text.replace("ailig 0.3","ailig 0.4",1).replace("profile pure","profile "+profile,1)
    text=text.replace("(state:frame)","(selector:u32,state:frame)").replace("u64.add.checked total value","call.table zadd,zkeep selector total value")
    return text+"""fn zadd(a:u64,b:u64) -> u64
  block entry(a:u64,b:u64)
    let result:u64 = u64.add.checked a b
    return result
end
fn zkeep(a:u64,b:u64) -> u64
  block entry(a:u64,b:u64)
    return a
end
fn zzunused() -> u64
  block entry()
    let result:u64 = 0
    return result
end
"""


def fixture(profile,selector=0,cyclic=False):
    text=source(profile);module=frontend.lower(text)[3]
    body=next(b for b in module["bodies"] if b["function"]=="step")
    parameters=body["blocks"][0]["parameters"]
    nodes=[{"next":{"case":"some","value":{"index":1}},"value":0 if cyclic else 1},
           {"next":{"case":"some","value":{"index":2}},"value":0 if cyclic else 2},
           {"next":{"case":"some","value":{"index":0}} if cyclic else {"case":"none"},"value":0 if cyclic else 3}]
    values=[selector,{"current":{"case":"some","value":{"index":0}},"graph":{"nodes":nodes},"total":0}]
    arguments=[{"type_sha256":p["type_sha256"],"value":v} for p,v in zip(parameters,values,strict=True)]
    return text,frontend.compile(text,arguments,LIMITS)


def changed_signatures(program,patch,parameters):
    result=deepcopy(program);module=result["module"];old=module["interface"]
    types=[];ids={}
    for entry in old["types"]:
        node=deepcopy(entry["type"])
        if node["kind"]=="function" and node["parameters"]==parameters:node.update(patch)
        new=build_language_type_descriptor_0_3(old["profile"],node)
        ids[entry["type_sha256"]]=new["type_sha256"];types.append(new)
    functions=[{**f,"type_sha256":ids[f["type_sha256"]]} for f in old["functions"]]
    interface=build_typed_module_interface_0_3(old["module"],old["profile"],sorted(types,key=lambda t:t["type_sha256"]),functions)
    for body in module["bodies"]:
        body["interface"]=interface;body.pop("body_sha256");body["body_sha256"]=canonical_hash(body)
    module["interface"]=interface;module.pop("linked_sha256");module["linked_sha256"]=canonical_hash(module)
    result.pop("plan_sha256");result["plan_sha256"]=canonical_hash(result)
    return result


class ProfileControlTests(unittest.TestCase):
    def native(self,command,value,*args):
        self.assertTrue(BIN.is_file())
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"input.json";path.write_bytes(value.encode("utf-8") if isinstance(value,str) else canonical_bytes(value))
            return subprocess.run([str(BIN),command,str(path),*args],capture_output=True,timeout=30)

    def native_epoch(self,program,current,cancel=False):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"checkpoint.json";path.write_bytes(canonical_bytes(current))
            return self.native("cancel-loop-epoch-0.4" if cancel else "execute-loop-epoch-0.4",program,str(path),current["checkpoint_sha256"])

    def test_profile_graph_dispatch_and_epoch_execution(self):
        identities=set()
        for profile in PROFILES:
            for selector in (0,1):
                text,program=fixture(profile,selector)
                native=self.native("compile-g-epoch-0.4",text,json.dumps(program["arguments"]),json.dumps(LIMITS))
                self.assertEqual(0,native.returncode,native.stderr.decode())
                self.assertEqual(canonical_bytes(program),canonical_bytes(json.loads(native.stdout)))
                if selector==0:identities.add(program["plan_sha256"])
                current=epoch.start(program)
                original=deepcopy(program["arguments"])
                for index in range(3):
                    result=epoch.execute_epoch(program,current,current["checkpoint_sha256"])
                    native=self.native_epoch(program,current)
                    self.assertEqual(0,native.returncode,native.stderr.decode())
                    self.assertEqual(canonical_bytes(result),canonical_bytes(json.loads(native.stdout)))
                    current=result["checkpoint"]
                self.assertEqual("completed",result["status"])
                self.assertEqual(6 if selector==0 else 0,current["arguments"][1]["value"]["total"])
                self.assertEqual(original,program["arguments"])
        self.assertEqual(4,len(identities))

    def test_profile_cycles_yield_and_cancel_and_foreign_checkpoint_fails(self):
        checkpoints=[]
        for profile in PROFILES:
            _,program=fixture(profile,cyclic=True)
            current=epoch.start(program);checkpoints.append((program,current))
            result=epoch.execute_epoch(program,current,current["checkpoint_sha256"])
            self.assertEqual("yielded",result["status"])
            cancelled=epoch.execute_epoch(program,result["checkpoint"],result["checkpoint"]["checkpoint_sha256"],True)
            native=self.native_epoch(program,result["checkpoint"],True)
            self.assertEqual(0,native.returncode,native.stderr.decode())
            self.assertEqual(canonical_bytes(cancelled),canonical_bytes(json.loads(native.stdout)))
            self.assertEqual(("cancelled",0),(cancelled["status"],cancelled["steps"]))
        program,_=checkpoints[-1];_,foreign=checkpoints[0]
        with self.assertRaises(ValidationError):epoch.execute_epoch(program,foreign,foreign["checkpoint_sha256"])
        self.assertNotEqual(0,self.native_epoch(program,foreign).returncode)

    def test_effectful_or_foreign_abi_declarations_are_not_epoch_programs(self):
        _,program=fixture("systems")
        for patch in ({"effects":["external"]},{"abi":"c"}):
            bad=changed_signatures(program,patch,[])
            validate_structured_linked_module_0_3(bad["module"])
            with self.assertRaisesRegex(ValidationError,"effect-free AILIG"):epoch.start(bad)
            native=self.native("start-loop-epochs-0.4",bad)
            self.assertNotEqual(0,native.returncode);self.assertIn("effect-free AILIG",native.stderr.decode())
        bad=changed_signatures(program,{"abi":"c"},[{"kind":"primitive","name":"u64"}]*2)
        with self.assertRaises(ValidationError):validate_structured_linked_module_0_3(bad["module"])
        self.assertNotEqual(0,self.native("derive-structured-linked-requirements-0.3",bad["module"]).returncode)

    def test_dynamic_tables_do_not_enter_temporal_memory_lowering(self):
        from ailig.structured_memory_binding_0_3 import validate_structured_memory_binding_0_3
        _,program=fixture("hosted")
        binding={"schema":"ailig.structured-memory-binding/0.3","module":program["module"],"access_plan":{},"placements":[],"read_only":True}
        binding["binding_sha256"]=canonical_hash(binding)
        with self.assertRaisesRegex(ValidationError,"indirect tables have no temporal memory lowering"):validate_structured_memory_binding_0_3(binding)
        native=self.native("validate-structured-memory-binding-0.3",binding)
        self.assertNotEqual(0,native.returncode)
        self.assertIn("indirect tables have no temporal memory lowering",native.stderr.decode())

    def test_profile_epoch_projection_and_schema(self):
        from jsonschema import Draft202012Validator
        from referencing import Registry, Resource
        from referencing.jsonschema import DRAFT202012
        resources=[]
        for path in (ROOT/"schemas").glob("*.schema.json"):
            item=json.loads(path.read_text(encoding="utf-8"));resources.append((item["$id"],Resource.from_contents(item,default_specification=DRAFT202012)))
        schema=json.loads((ROOT/"schemas/g-epoch-source-map-0.4.schema.json").read_text(encoding="utf-8"))
        validator=Draft202012Validator(schema,registry=Registry().with_resources(resources))
        for profile in PROFILES:
            text,program=fixture(profile)
            formatted=frontend.format(text)
            self.assertEqual(formatted,frontend.format(formatted))
            self.assertEqual(program,frontend.compile(formatted,program["arguments"],LIMITS))
            native=self.native("format-g-epoch-0.4",text)
            self.assertEqual(0,native.returncode,native.stderr.decode());self.assertEqual(formatted,native.stdout.decode())
            mapping=frontend.source_map(text,"profile.ailig");validator.validate(mapping)
            native=self.native("source-map-g-epoch-0.4",text,"profile.ailig")
            self.assertEqual(0,native.returncode,native.stderr.decode())
            self.assertEqual(canonical_bytes(mapping),canonical_bytes(json.loads(native.stdout)))

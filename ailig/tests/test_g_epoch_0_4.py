from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

from ailig import g_epoch_0_4 as frontend, structured_epoch_0_4 as epoch
from ailig.tests.test_structured_epoch_0_4 import fixture
from ailig.validator import ValidationError, canonical_bytes
from ailig.g_bounded_parser_0_3 import BoundedSyntaxError

BIN=Path(__file__).parents[1]/"validator-rs/target/debug"/("ailig-validator.exe" if os.name=="nt" else "ailig-validator")
SOURCE="""ailig 0.3
module epoch.counter
profile pure
epoch predicate step state state fuel 2
alias count = u64
export fn predicate(limit:count,state:count) -> bool
  block entry(limit:count,state:count)
    let condition:bool = u64.lt state limit
    return condition
end
export fn step(limit:count,state:count) -> count
  block entry(limit:count,state:count)
    let one:count = 1
    let next:count = u64.add.checked state one
    return next
end
"""

class EpochSourceTests(unittest.TestCase):
    def native(self, command, source, *args):
        self.assertTrue(BIN.is_file(), "native conformance binary required")
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"source.ailig";path.write_bytes(source.encode("utf-8"))
            return subprocess.run([str(BIN), command, str(path), *args], capture_output=True, timeout=30)

    def compile_both(self,source=SOURCE,arguments=None,limits=None):
        base=fixture();arguments=base["arguments"] if arguments is None else arguments;limits=limits or base["limits"]
        py=frontend.compile(source,arguments,limits)
        rust=self.native("compile-g-epoch-0.4",source,json.dumps(arguments),json.dumps(limits))
        self.assertEqual(0,rust.returncode,rust.stderr.decode())
        self.assertEqual(canonical_bytes(py),canonical_bytes(json.loads(rust.stdout)))
        return py

    def test_real_source_executes_across_epochs(self):
        program=self.compile_both();self.assertEqual(fixture(),program)
        first=epoch.start(program)
        result=epoch.execute_epoch(program,first,first["checkpoint_sha256"])
        self.assertEqual(("yielded",2),(result["status"],result["steps"]))
        result=epoch.execute_epoch(program,result["checkpoint"],result["checkpoint"]["checkpoint_sha256"])
        self.assertEqual(("completed",3),(result["status"],result["checkpoint"]["arguments"][1]["value"]))

    def test_projection_roundtrip_and_original_source_map(self):
        for source in (SOURCE,SOURCE.replace("\n","\r\n"),"# example\n"+SOURCE):
            formatted=frontend.format(source)
            self.assertEqual(formatted,frontend.format(formatted))
            self.assertEqual(formatted,self.native("format-g-epoch-0.4",source).stdout.decode())
            self.assertEqual(self.compile_both(source),self.compile_both(formatted))
            mapping=frontend.source_map(source,"counter.ailig")
            native=self.native("source-map-g-epoch-0.4",source,"counter.ailig")
            self.assertEqual(0,native.returncode,native.stderr.decode())
            self.assertEqual(canonical_bytes(mapping),canonical_bytes(json.loads(native.stdout)))
            self.assertEqual(mapping,frontend.validate_source_map(mapping,source))
            entry=next(e for e in mapping["body_map"]["entries"] if e["identity"]=="next")
            self.assertIn("let next:",source.splitlines()[entry["line"]-1])
            bad=deepcopy(mapping);bad["epoch"]["fuel"]=1
            with self.assertRaises(ValidationError):frontend.validate_source_map(bad,source)
            with self.assertRaises(ValidationError):frontend.validate_source_map(mapping,source+"\n")

    def test_invalid_declarations_contracts_and_arguments_rejected(self):
        base=fixture()
        for old,new in (("fuel 2","fuel 0"),("fuel 2","fuel 65"),("fuel 2","fuel 02"),("state state","state missing"),("epoch predicate step","epoch missing step"),("epoch predicate step","epoch predicate missing"),("profile pure","profile hosted"),("fuel 2","fuel 2 extra"),("state state","state state fuel 1")):
            source=SOURCE.replace(old,new)
            with self.subTest(source=new):
                with self.assertRaises((ValidationError,ValueError,BoundedSyntaxError)):frontend.compile(source,base["arguments"],base["limits"])
                self.assertNotEqual(0,self.native("compile-g-epoch-0.4",source,json.dumps(base["arguments"]),json.dumps(base["limits"])).returncode)
                with self.assertRaises((ValidationError,ValueError,BoundedSyntaxError)):frontend.format(source)
                self.assertNotEqual(0,self.native("format-g-epoch-0.4",source).returncode)
        for arguments in ([],base["arguments"][:1],[*base["arguments"],base["arguments"][0]]):
            with self.assertRaises(ValidationError):frontend.compile(SOURCE,arguments,base["limits"])
            self.assertNotEqual(0,self.native("compile-g-epoch-0.4",SOURCE,json.dumps(arguments),json.dumps(base["limits"])).returncode)

    def test_indirect_dispatch_inside_resumable_source_loop(self):
        source=SOURCE.replace("limit:count,state:count", "index:u32,limit:count,state:count")
        source=source.replace("    let one:count = 1\n    let next:count = u64.add.checked state one", "    let next:count = call.table zidentity,zincrement index state")
        source+="""fn zidentity(value:count) -> count
  block entry(value:count)
    return value
end
fn zincrement(value:count) -> count
  block entry(value:count)
    let one:count = 1
    let next:count = u64.add.checked value one
    return next
end
"""
        module=frontend.lower(source)[3]
        ids={t["type"]["name"]:t["type_sha256"] for t in module["interface"]["types"] if t["type"]["kind"]=="primitive"}
        for index in (0,1):
            arguments=[{"type_sha256":ids["u32"],"value":index},{"type_sha256":ids["u64"],"value":3},{"type_sha256":ids["u64"],"value":0}]
            program=self.compile_both(source,arguments)
            current=epoch.start(program)
            result=epoch.execute_epoch(program,current,current["checkpoint_sha256"])
            self.assertEqual("yielded",result["status"])
            self.assertEqual(2 if index else 0,result["checkpoint"]["arguments"][2]["value"])
            if index:
                result=epoch.execute_epoch(program,result["checkpoint"],result["checkpoint"]["checkpoint_sha256"])
                self.assertEqual("completed",result["status"])
            else:
                result=epoch.execute_epoch(program,result["checkpoint"],result["checkpoint"]["checkpoint_sha256"],True)
                self.assertEqual(("cancelled",0),(result["status"],result["steps"]))

    def test_public_map_schema_is_closed(self):
        root=Path(__file__).parents[1]/"schemas"
        resources=[]
        for path in root.glob("*.schema.json"):
            schema=json.loads(path.read_text(encoding="utf-8"))
            if "$id" in schema:resources.append((schema["$id"],Resource.from_contents(schema,default_specification=DRAFT202012)))
        schema=json.loads((root/"g-epoch-source-map-0.4.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        validator=Draft202012Validator(schema,registry=Registry().with_resources(resources))
        mapping=frontend.source_map(SOURCE,"counter.ailig");validator.validate(mapping)
        mapping["epoch"]["authority"]=True
        self.assertTrue(list(validator.iter_errors(mapping)))

    def test_input_limits_and_unknown_directive_fail_closed(self):
        for source in (SOURCE+" "*1048576,SOURCE.replace("epoch predicate step state state fuel 2", "epoch predicate step state state fuel 2\nepoch predicate step state state fuel 2")):
            with self.assertRaises((ValidationError,ValueError,BoundedSyntaxError)):frontend.compile(source,fixture()["arguments"],fixture()["limits"])
            self.assertNotEqual(0,self.native("format-g-epoch-0.4",source).returncode)

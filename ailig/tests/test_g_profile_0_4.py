import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from copy import deepcopy
from ailig import g_profile_0_4 as frontend, systems_integer_0_4 as integers
from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.tests.test_indirect_call_0_4 import SOURCE as DISPATCH
from ailig.validator import ValidationError,canonical_bytes

ROOT=Path(__file__).parents[1]
BIN=ROOT/"validator-rs/target/debug"/("ailig-validator.exe" if os.name=="nt" else "ailig-validator")
LIMITS=build_structured_linked_execution_limits_0_3(8,100,100,1024,8192)


def in_profile(source,profile):return source.replace("ailig 0.3","ailig 0.4",1).replace("profile pure","profile "+profile,1)


class ProfileSourceTests(unittest.TestCase):
    def native(self,command,source,*args):
        self.assertTrue(BIN.is_file(),"native conformance binary required")
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"source.ailig";path.write_bytes(source.encode("utf-8"))
            return subprocess.run([str(BIN),command,str(path),*args],capture_output=True,timeout=30)

    def both(self,source,entrypoint,values):
        interface,_,module=frontend.compile(source)
        function=next(f for f in interface["functions"] if f["name"]==entrypoint)
        descriptors={t["type_sha256"]:t["type"] for t in interface["types"]}
        signature=descriptors[function["type_sha256"]]
        ids={canonical_bytes(t["type"]):t["type_sha256"] for t in interface["types"]}
        arguments=[{"type_sha256":ids[canonical_bytes(node)],"value":value} for node,value in zip(signature["parameters"],values,strict=True)]
        py=execute_structured_linked_module_outcome_0_3(module,entrypoint,arguments,LIMITS)
        rust=self.native("run-g-profile-0.4",source,entrypoint,json.dumps(arguments),json.dumps(LIMITS))
        self.assertEqual(0,rust.returncode,rust.stderr.decode())
        self.assertEqual(canonical_bytes(py),canonical_bytes(json.loads(rust.stdout)))
        return py

    def integer_profile(self,profile):
        for opcode in sorted(integers.OPERATIONS):
            incoming,out=integers.types(opcode)
            params=",".join(f"{name}:{node['name']}" for name,node in zip(("a","b"),incoming))
            args="a" if len(incoming)==1 else "a b"
            source=f"ailig 0.4\nmodule profile.integer\nprofile {profile}\nexport fn main({params}) -> {out['name']}\n  block entry({params})\n    let answer:{out['name']} = {opcode} {args}\n    return answer\nend\n"
            with self.subTest(profile=profile,opcode=opcode):
                outcome=self.both(source,"main",[1]*len(incoming))
                self.assertEqual("succeeded",outcome["status"],outcome)

    def test_aliases_calls_roundtrip_maps_and_profile_identities(self):
        identities=set()
        source=DISPATCH.replace("call.table double,identity index value","call double value")
        for profile in frontend.PROFILES:
            text=in_profile(source,profile)
            interface,bodies,module=frontend.compile(text)
            native=self.native("compile-g-profile-0.4",text)
            self.assertEqual(0,native.returncode,native.stderr.decode())
            self.assertEqual(canonical_bytes({"interface":interface,"bodies":bodies,"linked":module}),canonical_bytes(json.loads(native.stdout)))
            self.assertEqual(profile,interface["profile"]);identities.add(module["linked_sha256"])
            self.assertEqual("succeeded",self.both(text,"choose",[0,21])["status"])
            example=in_profile((ROOT/"examples/systems_integer.ailig").read_text(encoding="utf-8"),profile)
            for original in (example,"# example\n"+example.replace("\n","\r\n")):
                formatted=frontend.format(original)
                self.assertEqual(formatted,frontend.format(formatted))
                self.assertEqual(frontend.compile(original),frontend.compile(formatted))
                self.assertEqual(formatted,self.native("format-g-profile-0.4",original).stdout.decode())
                mapping=frontend.source_map(original,"example.ailig")
                native=self.native("source-map-g-profile-0.4",original,"example.ailig")
                self.assertEqual(0,native.returncode,native.stderr.decode())
                self.assertEqual(canonical_bytes(mapping),canonical_bytes(json.loads(native.stdout)))
                self.assertEqual(mapping,frontend.validate_source_map(mapping,original))
                bad=deepcopy(mapping);bad["profile"]="unknown"
                with self.assertRaises(ValidationError):frontend.validate_source_map(bad,original)
        self.assertEqual(4,len(identities))

    def test_literals_are_not_rewritten_as_header_or_type_metadata(self):
        source="""ailig 0.3
module profile.literal
profile pure
export fn main() -> string<64>
  block entry()
    let answer:string<64> = "profile pure type_sha256 ailig 0.3"
    return answer
end
"""
        for profile in frontend.PROFILES:
            text=in_profile(source,profile)
            interface,_,module=frontend.compile(text)
            literal=module["bodies"][0]["blocks"][0]["operations"][0]["inputs"][0]["literal"]
            self.assertEqual("profile pure type_sha256 ailig 0.3",literal)
            self.assertEqual("succeeded",self.both(text,"main",[])["status"])

    def test_public_source_map_schema(self):
        from jsonschema import Draft202012Validator
        from referencing import Registry, Resource
        from referencing.jsonschema import DRAFT202012
        resources=[]
        for path in (ROOT/"schemas").glob("*.schema.json"):
            item=json.loads(path.read_text(encoding="utf-8"))
            resources.append((item["$id"],Resource.from_contents(item,default_specification=DRAFT202012)))
        schema=json.loads((ROOT/"schemas/g-profile-source-map-0.4.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        validator=Draft202012Validator(schema,registry=Registry().with_resources(resources))
        source=in_profile(DISPATCH.replace("call.table double,identity index value","call double value"),"systems")
        mapping=frontend.source_map(source,"example.ailig");validator.validate(mapping)
        mapping["authority"]=True
        self.assertTrue(list(validator.iter_errors(mapping)))

    def test_typed_value_dispatch_profiles_and_unknown_profiles(self):
        for profile in frontend.PROFILES[1:]:
            text=in_profile(DISPATCH,profile)
            self.assertEqual("succeeded",self.both(text,"choose",[0,21])["status"])
            self.assertEqual("succeeded",self.both(text,"choose",[1,21])["status"])
        for text in (DISPATCH,in_profile(DISPATCH,"unknown"),in_profile(DISPATCH,"system"),in_profile(DISPATCH,"pure")+" "*1048576):
            with self.assertRaises((ValidationError,BoundedSyntaxError)):frontend.compile(text)
            self.assertNotEqual(0,self.native("compile-g-profile-0.4",text).returncode)


for _profile in frontend.PROFILES:
    def _test(self,profile=_profile):self.integer_profile(profile)
    setattr(ProfileSourceTests,"test_all_integer_operations_"+_profile,_test)

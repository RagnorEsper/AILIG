from __future__ import annotations
import json,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from jsonschema import Draft202012Validator
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3,format_g_structured_0_3,parse_structured_type_0_3
from ailig.g_structured_source_map_0_3 import build_g_structured_source_map_0_3,validate_g_structured_source_map_0_3
from ailig.g_structured_transaction_0_3 import run_g_structured_transaction_0_3,validate_g_structured_transaction_0_3
from ailig.fixed_width_integer_conformance_0_3 import (
    VECTORS_PATH as FIXED_WIDTH_VECTORS_PATH,
    evaluate_fixed_width_integer_conformance_0_3,evaluate_fixed_width_integer_rust_slice_0_3,
    load_and_validate_fixed_width_integer_vectors_0_3,
)
from ailig.result_language_conformance_0_3 import VECTORS_PATH,evaluate_result_language_conformance_0_3,load_and_validate_result_language_vectors_0_3
from ailig.algebraic_language_conformance_0_3 import (
    VECTORS_PATH as ALGEBRAIC_VECTORS_PATH,
    evaluate_algebraic_language_conformance_0_3,
    load_and_validate_algebraic_language_vectors_0_3,
)
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.structured_linked_executor_0_3 import execute_structured_linked_module_0_3
from ailig.validator import ValidationError

SOURCE='''ailig 0.3
module structured.source
profile pure
export fn choose(enabled:bool, value:u64) -> u64
  block double-path(value:u64)
    let called:u64 = call double value
    jump return(called)
  block entry(enabled:bool, value:u64)
    branch enabled then double-path(value) else return(value)
  block return(result:u64)
    return result
end
fn double(value:u64) -> u64
  block entry(value:u64)
    let doubled:u64 = u64.add.checked value value
    return doubled
end
'''
RESULT_SOURCE='''ailig 0.3
module structured.result
profile pure
export fn propagate(incoming:result<u64,string<16>>) -> result<u64,string<16>>
  block entry(incoming:result<u64,string<16>>)
    let is-ok:bool = result.is-ok incoming
    branch is-ok then success(incoming) else error(incoming)
  block error(incoming:result<u64,string<16>>)
    let payload:string<16> = result.error-value incoming
    let propagated:result<u64,string<16>> = result.error payload
    return propagated
  block success(incoming:result<u64,string<16>>)
    let payload:u64 = result.ok-value incoming
    let propagated:result<u64,string<16>> = result.ok payload
    return propagated
end
'''
ALGEBRAIC_SOURCE='''ailig 0.3
module structured.algebraic
profile pure
export fn make-none() -> option<u64>
  block entry()
    let absent:option<u64> = option.none
    return absent
end
export fn pipeline(flag:bool,number:u64) -> u64
  block entry(flag:bool,number:u64)
    let pair:tuple<u64,bool> = tuple.make number flag
    let first:u64 = tuple.get 0 pair
    let tagged:variant<failed:string<16>,ready:u64> = variant.make ready first
    let is-ready:bool = variant.is-case ready tagged
    let untagged:u64 = variant.case-value ready tagged
    let optional:option<u64> = option.some untagged
    let is-some:bool = option.is-some optional
    let unwrapped:u64 = option.some-value optional
    return unwrapped
end
'''
ROOT=Path(__file__).resolve().parents[1];AILIG_BINARY=ROOT/"validator-rs"/"target"/"debug"/("ailig.exe" if os.name=="nt" else "ailig")

class StructuredGParser03Tests(unittest.TestCase):
    def test_source_compiles_and_executes_lazy_call(self)->None:
        interface,_,linked=compile_g_structured_0_3(SOURCE);types={item["type"].get("name"):item["type_sha256"] for item in interface["types"] if item["type"].get("kind")=="primitive"};limits=build_structured_linked_execution_limits_0_3(8,100,100,64,256)
        args=lambda flag,value:[{"type_sha256":types["bool"],"value":flag},{"type_sha256":types["u64"],"value":value}]
        self.assertEqual(42,execute_structured_linked_module_0_3(linked,"choose",args(True,21),limits)["result"]["value"])
        self.assertEqual(2**64-1,execute_structured_linked_module_0_3(linked,"choose",args(False,2**64-1),limits)["result"]["value"])
    def test_formatter_is_idempotent(self)->None:
        formatted=format_g_structured_0_3(SOURCE);self.assertEqual(formatted,format_g_structured_0_3(formatted))
    def test_rejects_cycle_through_cir_validator(self)->None:
        with self.assertRaisesRegex(Exception,"acyclic"):
            compile_g_structured_0_3(SOURCE.replace("jump return(called)","jump double-path(called)"))
    def test_source_map_covers_blocks_operations_and_terminators(self)->None:
        value=build_g_structured_source_map_0_3(SOURCE,"src/main.ailig");validate_g_structured_source_map_0_3(value,SOURCE)
        self.assertEqual(10,len(value["entries"]));self.assertEqual({"block","operation","terminator"},{item["kind"] for item in value["entries"]})
        with self.assertRaisesRegex(ValueError,"mismatch"):validate_g_structured_source_map_0_3(value,SOURCE+"\n")
    def test_constants_and_three_port_select_are_source_expressible(self)->None:
        source='''ailig 0.3\nmodule structured.constants\nprofile pure\nexport fn main() -> u64\n  block entry()\n    let condition:bool = true\n    let left:u64 = 41\n    let right:u64 = 1\n    let answer:u64 = value.select condition left right\n    return answer\nend\n'''
        interface,_,linked=compile_g_structured_0_3(source);limits=build_structured_linked_execution_limits_0_3(4,50,50,32,64)
        self.assertEqual(41,execute_structured_linked_module_0_3(linked,"main",[],limits)["result"]["value"])
    def test_algebraic_projection_is_lossless_from_source(self)->None:
        nested=parse_structured_type_0_3("option<tuple<u64,variant<failed:string<8>,ready:u64>>>",1)
        self.assertEqual("option",nested["kind"]);self.assertEqual("tuple",nested["value"]["kind"]);self.assertEqual("variant",nested["value"]["elements"][1]["kind"])
        interface,_,linked=compile_g_structured_0_3(ALGEBRAIC_SOURCE)
        ids={json.dumps(item["type"],sort_keys=True):item["type_sha256"] for item in interface["types"]}
        bool_id=ids[json.dumps({"kind":"primitive","name":"bool"},sort_keys=True)]
        u64_id=ids[json.dumps({"kind":"primitive","name":"u64"},sort_keys=True)]
        limits=build_structured_linked_execution_limits_0_3(16,100,100,64,256)
        args=[{"type_sha256":bool_id,"value":True},{"type_sha256":u64_id,"value":42}]
        receipt=execute_structured_linked_module_0_3(linked,"pipeline",args,limits)
        self.assertEqual(42,receipt["result"]["value"])
        self.assertEqual(["tuple.make","tuple.get","variant.make","variant.is-case","variant.case-value","option.some","option.is-some","option.some-value"],[item["op"] for item in receipt["trace"] if "op" in item])
        none=execute_structured_linked_module_0_3(linked,"make-none",[],limits)
        self.assertEqual({"case":"none"},none["result"]["value"])
        formatted=format_g_structured_0_3(ALGEBRAIC_SOURCE);self.assertEqual(formatted,format_g_structured_0_3(formatted))
        if AILIG_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path=Path(directory)/"algebraic.ailig";path.write_bytes(ALGEBRAIC_SOURCE.encode("utf-8"))
                python_interface,python_bodies,python_linked=compile_g_structured_0_3(ALGEBRAIC_SOURCE)
                compiled=subprocess.run([str(AILIG_BINARY),"compile-g-structured-0.3",str(path)],capture_output=True,text=True,encoding="utf-8")
                self.assertEqual(0,compiled.returncode,compiled.stderr);self.assertEqual({"interface":python_interface,"bodies":python_bodies,"linked":python_linked},json.loads(compiled.stdout))

    def test_algebraic_source_rejects_noncanonical_or_invalid_selectors(self)->None:
        with self.assertRaisesRegex(Exception,"variant cases must be unique and sorted"):
            parse_structured_type_0_3("variant<ready:u64,failed:string<8>>",1)
        with self.assertRaisesRegex(Exception,"tuple.get requires an index"):
            compile_g_structured_0_3(ALGEBRAIC_SOURCE.replace("tuple.get 0 pair","tuple.get pair"))
        with self.assertRaisesRegex(Exception,"signature mismatch"):
            compile_g_structured_0_3(ALGEBRAIC_SOURCE.replace("variant.make ready first","variant.make missing first"))

    def test_result_projection_is_lossless_from_source(self)->None:
        nested=parse_structured_type_0_3("result<result<u64,string<8>>,string<16>>",1)
        self.assertEqual("result",nested["kind"]);self.assertEqual("result",nested["ok"]["kind"])
        interface,_,linked=compile_g_structured_0_3(RESULT_SOURCE)
        result_descriptor=next(item for item in interface["types"] if item["type"].get("kind")=="result")
        result_id=result_descriptor["type_sha256"];limits=build_structured_linked_execution_limits_0_3(8,100,100,64,256)
        for value in ({"case":"ok","value":42},{"case":"error","value":"falha"}):
            with self.subTest(case=value["case"]):
                receipt=execute_structured_linked_module_0_3(linked,"propagate",[{"type_sha256":result_id,"value":value}],limits)
                self.assertEqual(value,receipt["result"]["value"])
                operations=[item.get("op") for item in receipt["trace"] if "op" in item]
                self.assertIn("result.is-ok",operations);self.assertIn(f"result.{value['case']}-value",operations);self.assertIn(f"result.{value['case']}",operations)
                opposite="error" if value["case"]=="ok" else "ok";self.assertNotIn(f"result.{opposite}-value",operations)
        formatted=format_g_structured_0_3(RESULT_SOURCE);self.assertEqual(formatted,format_g_structured_0_3(formatted))
        mapped=build_g_structured_source_map_0_3(RESULT_SOURCE,"src/result.ailig");validate_g_structured_source_map_0_3(mapped,RESULT_SOURCE);self.assertEqual(11,len(mapped["entries"]))
        if AILIG_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path=Path(directory)/"result.ailig";path.write_bytes(RESULT_SOURCE.encode("utf-8"));interface,bodies,linked=compile_g_structured_0_3(RESULT_SOURCE)
                compiled=subprocess.run([str(AILIG_BINARY),"compile-g-structured-0.3",str(path)],capture_output=True,text=True,encoding="utf-8")
                self.assertEqual(0,compiled.returncode,compiled.stderr);self.assertEqual({"interface":interface,"bodies":bodies,"linked":linked},json.loads(compiled.stdout))
    def test_algebraic_language_vector_schema_is_public_and_valid(self)->None:
        schema=json.loads((ROOT/"schemas"/"algebraic-language-conformance-0.3.schema.json").read_text(encoding="utf-8"))
        vectors=json.loads(ALGEBRAIC_VECTORS_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema);Draft202012Validator(schema).validate(vectors)

    def test_algebraic_conformance_gate_is_hash_bound_and_cross_runtime(self)->None:
        vectors=load_and_validate_algebraic_language_vectors_0_3();self.assertEqual(["make-none","pipeline-roundtrip"],[case["id"] for case in vectors["cases"]])
        blocked=evaluate_algebraic_language_conformance_0_3();self.assertEqual("blocked",blocked["decision"]);self.assertEqual(["rust-binary-unavailable"],blocked["blockers"]);self.assertFalse(blocked["rust_parity"]);self.assertTrue(all(item["passed"] for item in blocked["results"]))
        tampered=json.loads(ALGEBRAIC_VECTORS_PATH.read_text(encoding="utf-8"));tampered["cases"][1]["expected"]=43
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"vectors.json";path.write_text(json.dumps(tampered),encoding="utf-8")
            with self.assertRaisesRegex(ValidationError,"canonical hash mismatch"):load_and_validate_algebraic_language_vectors_0_3(path)
        if AILIG_BINARY.exists():
            ready=evaluate_algebraic_language_conformance_0_3(AILIG_BINARY);self.assertEqual("ready",ready["decision"],ready["blockers"]);self.assertEqual([],ready["blockers"]);self.assertTrue(ready["rust_parity"]);self.assertTrue(all(item["passed"] for item in ready["results"]))

    def test_result_conformance_gate_is_hash_bound_and_cross_runtime(self)->None:
        vectors=load_and_validate_result_language_vectors_0_3();self.assertEqual({"ok","error"},{case["input"]["case"] for case in vectors["cases"]});self.assertEqual(["error-propagation","ok-propagation"],[case["id"] for case in vectors["cases"]])
        blocked=evaluate_result_language_conformance_0_3();self.assertEqual("blocked",blocked["decision"]);self.assertEqual(["rust-binary-unavailable"],blocked["blockers"]);self.assertFalse(blocked["rust_parity"]);self.assertTrue(all(item["passed"] for item in blocked["results"]))
        tampered=json.loads(VECTORS_PATH.read_text(encoding="utf-8"));tampered["cases"][0]["input"]["value"]="alterado"
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"vectors.json";path.write_text(json.dumps(tampered),encoding="utf-8")
            with self.assertRaisesRegex(ValidationError,"canonical hash mismatch"):load_and_validate_result_language_vectors_0_3(path)
        if AILIG_BINARY.exists():
            ready=evaluate_result_language_conformance_0_3(AILIG_BINARY);self.assertEqual("ready",ready["decision"],ready["blockers"]);self.assertEqual([],ready["blockers"]);self.assertTrue(ready["rust_parity"]);self.assertTrue(all(item["passed"] for item in ready["results"]))
    def test_fixed_width_integer_vector_schema_is_public_and_valid(self)->None:
        schema=json.loads((ROOT/"schemas"/"fixed-width-integer-conformance-0.3.schema.json").read_text(encoding="utf-8"))
        vectors=json.loads(FIXED_WIDTH_VECTORS_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema);Draft202012Validator(schema).validate(vectors)
        self.assertEqual(20,len(vectors["valid"]));self.assertEqual(21,len(vectors["invalid"]))
        self.assertEqual(140,len(vectors["operations"]))
        self.assertEqual({(kind,op) for kind in vectors["types"] for op in ("add.checked","sub.checked","mul.checked","div.checked","eq","lt","le","gt","ge")},{(case["type"],case["op"]) for case in vectors["operations"]})

    def test_fixed_width_conformance_without_rust_is_fail_closed_and_hash_bound(self)->None:
        vectors=load_and_validate_fixed_width_integer_vectors_0_3();self.assertEqual(["u8","u16","u32","u64","u128","i8","i16","i32","i64","i128"],vectors["types"])
        minimal={"vectors_sha256":"0"*64,"valid":[{"id":"case-u8-valid","type":"u8","value":7}],"invalid":[{"id":"case-u8-invalid","type":"u8","value":256}],"aggregates":[],"operations":[{"id":"case-u8-add","type":"u8","op":"add.checked","left":7,"right":2,"output":"u8","expected_status":"succeeded","expected":9,"expected_failure":None}]}
        with patch("ailig.fixed_width_integer_conformance_0_3.load_and_validate_fixed_width_integer_vectors_0_3",return_value=minimal):
            blocked=evaluate_fixed_width_integer_conformance_0_3()
        self.assertEqual("blocked",blocked["decision"]);self.assertEqual(["rust-binary-unavailable"],blocked["blockers"]);self.assertFalse(blocked["rust_parity"]);self.assertTrue(all(item["passed"] for item in blocked["results"]))
        tampered=json.loads(FIXED_WIDTH_VECTORS_PATH.read_text(encoding="utf-8"));tampered["valid"][0]["value"]=1
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"vectors.json";path.write_text(json.dumps(tampered),encoding="utf-8")
            with self.assertRaisesRegex(ValidationError,"canonical hash mismatch"):load_and_validate_fixed_width_integer_vectors_0_3(path)

    def _assert_fixed_width_rust_slice(self,kind:str)->None:
        self.assertTrue(AILIG_BINARY.exists(),f"AILIG binary is not built: {AILIG_BINARY}")
        ready=evaluate_fixed_width_integer_rust_slice_0_3(AILIG_BINARY,kind);self.assertEqual("ready",ready["decision"],ready["blockers"]);self.assertEqual([],ready["blockers"]);self.assertTrue(ready["rust_parity"],ready["blockers"])
    def test_fixed_width_rust_parity_u8(self)->None:self._assert_fixed_width_rust_slice("u8")
    def test_fixed_width_rust_parity_u16(self)->None:self._assert_fixed_width_rust_slice("u16")
    def test_fixed_width_rust_parity_u32(self)->None:self._assert_fixed_width_rust_slice("u32")
    def test_fixed_width_rust_parity_u64(self)->None:self._assert_fixed_width_rust_slice("u64")
    def test_fixed_width_rust_parity_u128(self)->None:self._assert_fixed_width_rust_slice("u128")
    def test_fixed_width_rust_parity_i8(self)->None:self._assert_fixed_width_rust_slice("i8")
    def test_fixed_width_rust_parity_i16(self)->None:self._assert_fixed_width_rust_slice("i16")
    def test_fixed_width_rust_parity_i32(self)->None:self._assert_fixed_width_rust_slice("i32")
    def test_fixed_width_rust_parity_i64(self)->None:self._assert_fixed_width_rust_slice("i64")
    def test_fixed_width_rust_parity_i128(self)->None:self._assert_fixed_width_rust_slice("i128")

    def test_integer_literals_require_canonical_decimal_spelling(self)->None:
        template="""ailig 0.3
module structured.integer-literal
profile pure
export fn main() -> i8
  block entry()
    let value:i8 = {literal}
    return value
end
"""
        for literal in ("-0","00","-00","01","-01"):
            with self.subTest(literal=literal):
                source=template.format(literal=literal)
                with self.assertRaisesRegex(Exception,"canonical decimal spelling"):compile_g_structured_0_3(source)
                if AILIG_BINARY.exists():
                    with tempfile.TemporaryDirectory() as directory:
                        path=Path(directory)/"literal.ailig";path.write_text(source,encoding="utf-8")
                        process=subprocess.run([str(AILIG_BINARY),"compile-g-structured-0.3",str(path)],capture_output=True,text=True,encoding="utf-8")
                        self.assertNotEqual(0,process.returncode);self.assertIn("canonical decimal spelling",process.stderr)

    def test_every_integer_width_is_source_expressible_and_executable(self)->None:
        cases=[
            ("case-i128","i128",-(2**127),0,"add.checked",-(2**127)),
            ("case-i16","i16",-(2**15),0,"add.checked",-(2**15)),
            ("case-i32","i32",-(2**31),0,"add.checked",-(2**31)),
            ("case-i64","i64",-(2**63),0,"add.checked",-(2**63)),
            ("case-i8","i8",-7,2,"div.checked",-3),
            ("case-u128","u128",2**128-1,0,"add.checked",2**128-1),
            ("case-u16","u16",2**16-1,0,"add.checked",2**16-1),
            ("case-u32","u32",2**32-1,0,"add.checked",2**32-1),
            ("case-u64","u64",2**64-1,0,"add.checked",2**64-1),
            ("case-u8","u8",2**8-1,0,"add.checked",2**8-1),
        ]
        sections=[]
        for entrypoint,kind,left,right,operation,_ in cases:
            sections.append(f"""export fn {entrypoint}() -> {kind}
  block entry()
    let left:{kind} = {left}
    let right:{kind} = {right}
    let result:{kind} = {kind}.{operation} left right
    return result
end
""")
        source="ailig 0.3\nmodule structured.integer-widths\nprofile pure\n"+"".join(sections)
        interface,bodies,linked=compile_g_structured_0_3(source)
        limits=build_structured_linked_execution_limits_0_3(8,200,200,512,512)
        python_transactions={}
        observed=set()
        for entrypoint,kind,_,_,operation,expected in cases:
            transaction=run_g_structured_transaction_0_3(source,"src/integer-widths.ailig",entrypoint,[],limits)
            self.assertEqual("succeeded",transaction["status"])
            self.assertEqual(expected,transaction["execution"]["receipt"]["result"]["value"])
            python_transactions[entrypoint]=transaction
            observed.update(item["op"] for item in transaction["execution"]["receipt"]["trace"] if "op" in item)
            self.assertIn(f"const.{kind}",observed)
            self.assertIn(f"{kind}.{operation}",observed)
        with self.assertRaisesRegex(Exception,"integer outside u128"):
            compile_g_structured_0_3(source.replace(str(2**128-1),str(2**128),1))
        with self.assertRaisesRegex(Exception,"integer literal requires an integer output type"):
            compile_g_structured_0_3(source.replace("let left:i8 = -7","let left:bool = -7"))
        if AILIG_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                root=Path(directory);path=root/"integer-widths.ailig";path.write_bytes(source.encode("utf-8"))
                compiled=subprocess.run([str(AILIG_BINARY),"compile-g-structured-0.3",str(path)],capture_output=True,text=True,encoding="utf-8")
                self.assertEqual(0,compiled.returncode,compiled.stderr)
                self.assertEqual({"interface":interface,"bodies":bodies,"linked":linked},json.loads(compiled.stdout))
                args_path=root/"args.json";args_path.write_text("[]",encoding="utf-8")
                limits_path=root/"limits.json";limits_path.write_text(json.dumps(limits),encoding="utf-8")
                for entrypoint,_,_,_,_,_ in cases:
                    process=subprocess.run([str(AILIG_BINARY),"run-g-structured-transaction-0.3",str(path),"src/integer-widths.ailig",entrypoint,str(args_path),str(limits_path)],capture_output=True,text=True,encoding="utf-8")
                    self.assertEqual(0,process.returncode,process.stderr)
                    self.assertEqual(python_transactions[entrypoint],json.loads(process.stdout))

    def test_python_and_rust_compile_and_format_identically(self)->None:
        if not AILIG_BINARY.exists():self.skipTest("AILIG binary is not built")
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"main.ailig";path.write_bytes(SOURCE.encode("utf-8"))
            interface,bodies,linked=compile_g_structured_0_3(SOURCE)
            compiled=subprocess.run([str(AILIG_BINARY),"compile-g-structured-0.3",str(path)],capture_output=True,text=True,encoding="utf-8")
            formatted=subprocess.run([str(AILIG_BINARY),"format-g-structured-0.3",str(path)],capture_output=True,text=True,encoding="utf-8")
            self.assertEqual(0,compiled.returncode,compiled.stderr);self.assertEqual({"interface":interface,"bodies":bodies,"linked":linked},json.loads(compiled.stdout))
            self.assertEqual(0,formatted.returncode,formatted.stderr);self.assertEqual(format_g_structured_0_3(SOURCE),formatted.stdout)
            mapped=subprocess.run([str(AILIG_BINARY),"map-g-structured-0.3",str(path),"src/main.ailig"],capture_output=True,text=True,encoding="utf-8")
            self.assertEqual(0,mapped.returncode,mapped.stderr);self.assertEqual(build_g_structured_source_map_0_3(SOURCE,"src/main.ailig"),json.loads(mapped.stdout))
    def test_total_transaction_covers_compile_execute_and_failure(self)->None:
        interface,_,_=compile_g_structured_0_3(SOURCE);types={item["type"].get("name"):item["type_sha256"] for item in interface["types"] if item["type"].get("kind")=="primitive"};limits=build_structured_linked_execution_limits_0_3(8,100,100,64,256);args=[{"type_sha256":types["bool"],"value":True},{"type_sha256":types["u64"],"value":21}]
        value=run_g_structured_transaction_0_3(SOURCE,"src/main.ailig","choose",args,limits);self.assertEqual("succeeded",value["status"]);self.assertEqual(42,value["execution"]["receipt"]["result"]["value"]);validate_g_structured_transaction_0_3(value,SOURCE)
        invalid=run_g_structured_transaction_0_3(SOURCE.replace("block entry","block broken",1),"src/main.ailig","choose",args,limits);self.assertEqual("failed",invalid["status"]);self.assertEqual("compile_failed",invalid["execution"]["reason"])
        overflow=run_g_structured_transaction_0_3(SOURCE,"src/main.ailig","choose",[{"type_sha256":types["bool"],"value":True},{"type_sha256":types["u64"],"value":2**64-1}],limits);self.assertEqual("arithmetic_overflow",overflow["execution"]["failure"]["code"])
        if AILIG_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                root=Path(directory);source_path=root/"main.ailig";args_path=root/"args.json";limits_path=root/"limits.json";source_path.write_bytes(SOURCE.encode());args_path.write_text(json.dumps(args),encoding="utf-8");limits_path.write_text(json.dumps(limits),encoding="utf-8")
                process=subprocess.run([str(AILIG_BINARY),"run-g-structured-transaction-0.3",str(source_path),"src/main.ailig","choose",str(args_path),str(limits_path)],capture_output=True,text=True,encoding="utf-8");self.assertEqual(0,process.returncode,process.stderr);self.assertEqual(value,json.loads(process.stdout))

if __name__=="__main__":unittest.main()

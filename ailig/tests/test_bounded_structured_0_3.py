from __future__ import annotations
import unittest
import json,os,subprocess,tempfile
from pathlib import Path
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.typed_module_0_3 import build_typed_module_interface_0_3
from ailig.structured_control_flow_0_3 import build_structured_function_body_0_3
from ailig.structured_linked_module_0_3 import build_structured_linked_module_0_3
from ailig.structured_linked_executor_0_3 import execute_structured_linked_module_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3,validate_structured_linked_execution_outcome_0_3

ROOT=Path(__file__).resolve().parents[1];AILIG_BINARY=ROOT/"validator-rs"/"target"/"debug"/("ailig.exe" if os.name=="nt" else "ailig")

def port(name:str,type_id:str,source:str)->dict: return {"name":name,"type_sha256":type_id,"source":source}
def edge(type_id:str,source:str)->dict: return {"type_sha256":type_id,"source":source}

class BoundedStructured03Tests(unittest.TestCase):
    def setUp(self)->None:
        boolean={"kind":"primitive","name":"bool"};u64={"kind":"primitive","name":"u64"}
        descriptors=sorted([build_language_type_descriptor_0_3("pure",node) for node in (boolean,u64,{"kind":"function","parameters":[u64],"result":u64,"effects":[],"abi":"ailig"},{"kind":"function","parameters":[boolean,u64],"result":u64,"effects":[],"abi":"ailig"})],key=lambda item:item["type_sha256"])
        ids={item["type"]["name"]:item["type_sha256"] for item in descriptors if item["type"].get("kind")=="primitive"}; bool_id,u64_id=ids["bool"],ids["u64"]
        double_sig=next(item["type_sha256"] for item in descriptors if item["type"].get("kind")=="function" and len(item["type"]["parameters"])==1)
        choose_sig=next(item["type_sha256"] for item in descriptors if item["type"].get("kind")=="function" and len(item["type"]["parameters"])==2)
        self.interface=build_typed_module_interface_0_3("structured.demo","pure",descriptors,[{"name":"choose","type_sha256":choose_sig,"export":True},{"name":"double","type_sha256":double_sig,"export":False}])
        double=build_structured_function_body_0_3(self.interface,"double","entry",[{"name":"entry","parameters":[{"name":"value","type_sha256":u64_id}],"operations":[{"id":"doubled","op":"u64.add.checked","inputs":[port("left",u64_id,"param:value"),port("right",u64_id,"param:value")],"outputs":[{"name":"value","type_sha256":u64_id}],"effects":[]}],"terminator":{"kind":"return","value":edge(u64_id,"doubled:value")}}])
        choose_blocks=[
            {"name":"double-path","parameters":[{"name":"value","type_sha256":u64_id}],"operations":[{"id":"called","op":"call.pure","callee":"double","inputs":[port("arg0000",u64_id,"param:value")],"outputs":[{"name":"value","type_sha256":u64_id}],"effects":[]}],"terminator":{"kind":"jump","target":"return","arguments":[edge(u64_id,"called:value")]}},
            {"name":"entry","parameters":[{"name":"enabled","type_sha256":bool_id},{"name":"value","type_sha256":u64_id}],"operations":[],"terminator":{"kind":"branch","condition":edge(bool_id,"param:enabled"),"true_target":"double-path","true_arguments":[edge(u64_id,"param:value")],"false_target":"return","false_arguments":[edge(u64_id,"param:value")]}},
            {"name":"return","parameters":[{"name":"result","type_sha256":u64_id}],"operations":[],"terminator":{"kind":"return","value":edge(u64_id,"param:result")}},
        ]
        choose=build_structured_function_body_0_3(self.interface,"choose","entry",choose_blocks)
        self.linked=build_structured_linked_module_0_3(self.interface,{"choose":choose,"double":double},["choose"])
        self.bool_id,self.u64_id=bool_id,u64_id
        self.limits=build_structured_linked_execution_limits_0_3(8,100,100,64,256)
    def execute(self,enabled:bool,value:int)->dict:
        return execute_structured_linked_module_0_3(self.linked,"choose",[{"type_sha256":self.bool_id,"value":enabled},{"type_sha256":self.u64_id,"value":value}],self.limits)
    def test_lazy_false_branch_does_not_call_or_overflow(self)->None:
        receipt=self.execute(False,2**64-1)
        self.assertEqual(2**64-1,receipt["result"]["value"])
        self.assertNotIn("call.pure",[item.get("op") for item in receipt["trace"]])
    def test_true_branch_calls_pure_function(self)->None:
        receipt=self.execute(True,21)
        self.assertEqual(42,receipt["result"]["value"])
        self.assertIn("call.pure",[item.get("op") for item in receipt["trace"]])
    def test_python_and_rust_linked_receipts_are_identical(self)->None:
        if not AILIG_BINARY.exists():self.skipTest("AILIG binary is not built")
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);linked=root/"linked.json";arguments=root/"arguments.json";limits=root/"limits.json"
            linked.write_text(json.dumps(self.linked),encoding="utf-8");limits.write_text(json.dumps(self.limits),encoding="utf-8")
            for enabled,value in ((False,2**64-1),(True,21)):
                args=[{"type_sha256":self.bool_id,"value":enabled},{"type_sha256":self.u64_id,"value":value}];arguments.write_text(json.dumps(args),encoding="utf-8")
                process=subprocess.run([str(AILIG_BINARY),"execute-structured-linked-bounded-0.3",str(linked),"choose",str(arguments),str(limits)],capture_output=True,text=True,encoding="utf-8")
                self.assertEqual(0,process.returncode,process.stderr)
                self.assertEqual(execute_structured_linked_module_0_3(self.linked,"choose",args,self.limits),json.loads(process.stdout))
                outcome=subprocess.run([str(AILIG_BINARY),"execute-structured-linked-outcome-0.3",str(linked),"choose",str(arguments),str(limits)],capture_output=True,text=True,encoding="utf-8")
                self.assertEqual(0,outcome.returncode,outcome.stderr)
                self.assertEqual(execute_structured_linked_module_outcome_0_3(self.linked,"choose",args,self.limits),json.loads(outcome.stdout))
    def test_linked_outcome_is_total_for_success_and_failures(self)->None:
        args=[{"type_sha256":self.bool_id,"value":True},{"type_sha256":self.u64_id,"value":21}]
        success=execute_structured_linked_module_outcome_0_3(self.linked,"choose",args,self.limits);self.assertEqual("succeeded",success["status"]);validate_structured_linked_execution_outcome_0_3(success,self.linked)
        overflow=execute_structured_linked_module_outcome_0_3(self.linked,"choose",[{"type_sha256":self.bool_id,"value":True},{"type_sha256":self.u64_id,"value":2**64-1}],self.limits);self.assertEqual("arithmetic_overflow",overflow["failure"]["code"])
        missing=execute_structured_linked_module_outcome_0_3(self.linked,"missing",args,self.limits);self.assertEqual("invalid_entrypoint",missing["failure"]["code"])
        shallow=build_structured_linked_execution_limits_0_3(1,100,100,64,256);depth=execute_structured_linked_module_outcome_0_3(self.linked,"choose",args,shallow);self.assertEqual("call_depth_exceeded",depth["failure"]["code"])

if __name__=="__main__":unittest.main()

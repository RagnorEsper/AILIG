from __future__ import annotations
import json,os,subprocess,tempfile,unittest
from pathlib import Path
from ailig.structured_conditional_loop_0_4 import build_structured_conditional_loop_plan_0_4,execute_structured_conditional_loop_plan_0_4
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.typed_module_0_3 import build_typed_module_interface_0_3
from ailig.structured_control_flow_0_3 import build_structured_function_body_0_3
from ailig.structured_linked_module_0_3 import build_structured_linked_module_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.validator import ValidationError,canonical_hash
ROOT=Path(__file__).resolve().parents[1];RUST_BINARY=ROOT/"validator-rs"/"target"/"debug"/("ailig-validator.exe" if os.name=="nt" else "ailig-validator")
def fixture(maximum=5,namespace="loop.conditional"):
 boolean={"kind":"primitive","name":"bool"};integer={"kind":"primitive","name":"i64"};step_type={"kind":"function","parameters":[integer,integer],"result":integer,"effects":[],"abi":"ailig"};predicate_type={"kind":"function","parameters":[integer,integer],"result":boolean,"effects":[],"abi":"ailig"};descriptors=sorted([build_language_type_descriptor_0_3("hosted",item) for item in (boolean,integer,step_type,predicate_type)],key=lambda item:item["type_sha256"]);ids={item["type"].get("name"):item["type_sha256"] for item in descriptors if item["type"]["kind"]=="primitive"};b,u=ids["bool"],ids["i64"];signatures={item["type"]["result"]["name"]:item["type_sha256"] for item in descriptors if item["type"]["kind"]=="function"};interface=build_typed_module_interface_0_3(namespace,"hosted",descriptors,[{"name":"predicate","type_sha256":signatures["bool"],"export":True},{"name":"step","type_sha256":signatures["i64"],"export":True}]);parameters=[{"name":"limit","type_sha256":u},{"name":"state","type_sha256":u}]
 step=build_structured_function_body_0_3(interface,"step","entry",[{"name":"entry","parameters":parameters,"operations":[{"id":"value","op":"arith.add","inputs":[{"name":"left","type_sha256":u,"source":"param:state"},{"name":"right","type_sha256":u,"literal":1}],"outputs":[{"name":"value","type_sha256":u}],"effects":[]}],"terminator":{"kind":"return","value":{"source":"value:value","type_sha256":u}}}]);predicate=build_structured_function_body_0_3(interface,"predicate","entry",[{"name":"entry","parameters":parameters,"operations":[{"id":"value","op":"cmp.lt","inputs":[{"name":"left","type_sha256":u,"source":"param:state"},{"name":"right","type_sha256":u,"source":"param:limit"}],"outputs":[{"name":"value","type_sha256":b}],"effects":[]}],"terminator":{"kind":"return","value":{"source":"value:value","type_sha256":b}}}]);module=build_structured_linked_module_0_3(interface,{"predicate":predicate,"step":step},["predicate","step"]);limits=build_structured_linked_execution_limits_0_3(4,32,32,64,128);return build_structured_conditional_loop_plan_0_4(module,"predicate","step",[{"type_sha256":u,"value":3},{"type_sha256":u,"value":0}],1,maximum,limits)
class StructuredConditionalLoop04Tests(unittest.TestCase):
 def rust(self,value):
  with tempfile.TemporaryDirectory() as directory:
   path=Path(directory)/"conditional.json";path.write_text(json.dumps(value),encoding="utf-8");return subprocess.run([str(RUST_BINARY),"execute-structured-conditional-loop-0.4",str(path)],capture_output=True,text=True,encoding="utf-8")
 def test_predicate_false_completes_before_fuel_limit(self):
  value=fixture();receipt=execute_structured_conditional_loop_plan_0_4(value);self.assertEqual("completed",receipt["status"]);self.assertEqual(3,receipt["fuel_consumed"]);self.assertEqual(2,receipt["fuel_remaining"]);self.assertEqual(3,receipt["final_result"]["value"]);self.assertEqual([True,True,True,False],[item["condition"] for item in receipt["checks"]]);
  if RUST_BINARY.exists():
   process=self.rust(value);self.assertEqual(0,process.returncode,process.stderr);self.assertEqual(receipt,json.loads(process.stdout))
 def test_true_predicate_at_bound_reports_fuel_exhaustion(self):
  value=fixture(2);receipt=execute_structured_conditional_loop_plan_0_4(value);self.assertEqual("fuel-exhausted",receipt["status"]);self.assertEqual(2,receipt["final_result"]["value"]);self.assertEqual(0,receipt["fuel_remaining"]);self.assertEqual(3,len(receipt["checks"]));
  if RUST_BINARY.exists():
   process=self.rust(value);self.assertEqual(0,process.returncode,process.stderr);self.assertEqual(receipt,json.loads(process.stdout))
 def test_zero_fuel_is_rejected_in_both_runtimes(self):
  value=fixture();value["max_iterations"]=0;value["plan_sha256"]=canonical_hash({key:member for key,member in value.items() if key!="plan_sha256"})
  with self.assertRaisesRegex(ValidationError,"fuel is invalid"):execute_structured_conditional_loop_plan_0_4(value)
  if RUST_BINARY.exists():
   process=self.rust(value);self.assertNotEqual(0,process.returncode);self.assertIn("fuel is invalid",process.stderr)
if __name__=="__main__":unittest.main()

from __future__ import annotations
import json,os,subprocess,tempfile,unittest
from pathlib import Path
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.structured_memory_schedule_0_4 import build_structured_memory_schedule_0_4,execute_structured_memory_schedule_0_4
from ailig.tests.test_memory_access_plan_0_3 import plan
from ailig.tests.test_structured_memory_binding_0_3 import fixture as binding_fixture
from ailig.validator import ValidationError
ROOT=Path(__file__).resolve().parents[1];RUST_BINARY=ROOT/"validator-rs"/"target"/"debug"/("ailig-validator.exe" if os.name=="nt" else "ailig-validator")
def fixture(release_occurrence=0):
 binding=binding_fixture();access=plan();operations={item["id"]:item for item in access["program"]["operations"]};anchors=[("create","main","entry","before-operation","answer",0,0),("borrow","main","entry","after-operation","answer",0,0),("write","main","entry","before-terminator","jump",0,0),("read-left","helper","entry","before-operation","sum",0,0),("read-right","helper","entry","after-operation","sum",0,0),("release-loan","main","next","before-terminator","return",release_occurrence,0),("release-region","main","next","after-terminator","return",release_occurrence,0)];placements=[{"operation":operations[identity],"function":function,"block":block,"event":event,"anchor":anchor,"occurrence":occurrence,"order":order} for identity,function,block,event,anchor,occurrence,order in anchors];placements.sort(key=lambda item:(item["function"],item["block"],item["event"],item["anchor"],item["occurrence"],item["order"]));schedule=build_structured_memory_schedule_0_4(binding["module"],access["program"]["memory"],placements);integer=next(item["type_sha256"] for item in binding["module"]["interface"]["types"] if item["type"]=={"kind":"primitive","name":"i64"});arguments=[{"type_sha256":integer,"value":7},{"type_sha256":integer,"value":9}];limits=build_structured_linked_execution_limits_0_3(8,100,100,128,512);return schedule,arguments,limits
def branch_fixture(dead_release=False):
 from ailig.tests.test_structured_memory_execution_0_3 import branch_target_fixture
 value=branch_target_fixture(dead=False);program=value["value_program"]["access_plan"]["program"];operations={item["id"]:item for item in program["operations"]};release_block="unused" if dead_release else "next";anchors=[("create","main","entry","before-operation","answer"),("borrow","main","entry","after-operation","answer"),("write","main","entry","before-terminator","branch"),("read-left","helper","entry","before-operation","sum"),("read-right","helper","entry","after-operation","sum"),("release-loan","main",release_block,"before-terminator","return"),("release-region","main",release_block,"after-terminator","return")];placements=[{"operation":operations[identity],"function":function,"block":block,"event":event,"anchor":anchor,"occurrence":0,"order":0} for identity,function,block,event,anchor in anchors];placements.sort(key=lambda item:(item["function"],item["block"],item["event"],item["anchor"],item["occurrence"],item["order"]));return build_structured_memory_schedule_0_4(value["binding"]["module"],program["memory"],placements),value["arguments"],value["limits"]
class StructuredMemorySchedule04Tests(unittest.TestCase):
 def test_temporal_operations_follow_executed_cross_call_trace(self):
  schedule,arguments,limits=fixture();receipt=execute_structured_memory_schedule_0_4(schedule,"main",arguments,limits);self.assertEqual(16,receipt["result"]["value"]);self.assertEqual(["create","borrow","write","read-left","read-right","release-loan","release-region"],[item["operation_id"] for item in receipt["selection"]]);self.assertEqual("released",receipt["memory"]["regions"][0]["state"])
  if RUST_BINARY.exists():
   with tempfile.TemporaryDirectory() as directory:
    path=Path(directory)/"schedule.json";path.write_text(json.dumps(schedule),encoding="utf-8");process=subprocess.run([str(RUST_BINARY),"execute-structured-memory-schedule-0.4",str(path),"main",json.dumps(arguments),json.dumps(limits)],capture_output=True,text=True,encoding="utf-8");self.assertEqual(0,process.returncode,process.stderr);self.assertEqual(receipt,json.loads(process.stdout))
 def test_unexecuted_release_event_cannot_hide_escaping_loan(self):
  schedule,arguments,limits=fixture(release_occurrence=1)
  with self.assertRaisesRegex(ValidationError,"escapes program"):execute_structured_memory_schedule_0_4(schedule,"main",arguments,limits)
 def test_branch_selects_only_live_path_lifecycle(self):
  schedule,arguments,limits=branch_fixture(False);receipt=execute_structured_memory_schedule_0_4(schedule,"main",arguments,limits);self.assertEqual("released",receipt["memory"]["regions"][0]["state"])
  if RUST_BINARY.exists():
   with tempfile.TemporaryDirectory() as directory:
    path=Path(directory)/"branch-schedule.json";path.write_text(json.dumps(schedule),encoding="utf-8");process=subprocess.run([str(RUST_BINARY),"execute-structured-memory-schedule-0.4",str(path),"main",json.dumps(arguments),json.dumps(limits)],capture_output=True,text=True,encoding="utf-8");self.assertEqual(0,process.returncode,process.stderr);self.assertEqual(receipt,json.loads(process.stdout))
  schedule,arguments,limits=branch_fixture(True)
  with self.assertRaisesRegex(ValidationError,"escapes program"):execute_structured_memory_schedule_0_4(schedule,"main",arguments,limits)
if __name__=="__main__":unittest.main()

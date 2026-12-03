from __future__ import annotations
import json,os,subprocess,tempfile,unittest
from pathlib import Path
from ailig.structured_memory_unified_0_4 import build_structured_memory_unified_plan_0_4,execute_structured_memory_unified_plan_0_4
from ailig.tests.test_structured_memory_execution_0_3 import fixture as value_fixture
from ailig.tests.test_structured_memory_schedule_0_4 import fixture as schedule_fixture
from ailig.validator import ValidationError
ROOT=Path(__file__).resolve().parents[1];RUST_BINARY=ROOT/"validator-rs"/"target"/"debug"/("ailig-validator.exe" if os.name=="nt" else "ailig-validator")
def fixture():
 schedule,arguments,limits=schedule_fixture();value=value_fixture();program=value["value_program"];access=program["access_plan"];return build_structured_memory_unified_plan_0_4(schedule,"main",arguments,limits,access["allocations"],access["accesses"],program["initial_regions"],program["writes"])
class StructuredMemoryUnified04Tests(unittest.TestCase):
 def test_live_path_derives_temporal_access_and_value_execution(self):
  value=fixture();receipt=execute_structured_memory_unified_plan_0_4(value);self.assertEqual(16,receipt["result"]["value"]);self.assertEqual([7,9],[item["value"] for item in receipt["reads"]]);self.assertTrue(receipt["final_regions"][0]["bytes_hex"].startswith((42).to_bytes(8,"little",signed=True).hex()));self.assertEqual(["acquired","revoked"],[item["action"] for item in receipt["capability_events"]])
  if RUST_BINARY.exists():
   with tempfile.TemporaryDirectory() as directory:
    path=Path(directory)/"unified.json";path.write_text(json.dumps(value),encoding="utf-8");process=subprocess.run([str(RUST_BINARY),"execute-structured-memory-unified-0.4",str(path)],capture_output=True,text=True,encoding="utf-8");self.assertEqual(0,process.returncode,process.stderr);self.assertEqual(receipt,json.loads(process.stdout))
 def test_templates_must_cover_every_scheduled_physical_access(self):
  value=fixture();value["accesses"]=value["accesses"][:-1];from ailig.validator import canonical_hash;value["plan_sha256"]=canonical_hash({key:member for key,member in value.items() if key!="plan_sha256"})
  with self.assertRaisesRegex(ValidationError,"cover scheduled"):execute_structured_memory_unified_plan_0_4(value)
if __name__=="__main__":unittest.main()
